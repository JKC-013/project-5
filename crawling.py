import json
import os
import re
import asyncio
import random
from bs4 import BeautifulSoup
import chompjs
from tqdm.asyncio import tqdm

# Import curl_cffi for native Chrome TLS/JA3 fingerprint impersonation
from curl_cffi.requests import AsyncSession

INPUT_FILE = "filtered_product_ids.json"
OUTPUT_FILE = "scraped_products.json"
ERROR_FILE = "error_product_ids.txt"

# LOWERED CONCURRENCY & INCREASED JITTER: Keeps the firewall from flagging your IP
NUM_WORKERS = 8
MAX_RETRIES = 4
SESSION_CYCLE_LIMIT = 500  # Recreate the browser session every 500 pages processed


async def worker(worker_id, queue, pbar, results, stats):
    """Permanent worker loop that manages its own lifecycle and cycles sessions."""
    processed_count = 0
    session = None

    try:
        while True:
            # Cycle/Reset the browser session periodically to mimic a user closing/reopening tabs
            if session is None or processed_count >= SESSION_CYCLE_LIMIT:
                if session:
                    await session.close()

                # Pick a fresh Chromium base version every cycle
                chrome_version = random.choice(["chrome110", "chrome116", "chrome120"])
                session = AsyncSession(impersonate=chrome_version)
                processed_count = 0

            prod_id = await queue.get()
            if prod_id is None:
                queue.task_done()
                break

            url = f"https://www.glamira.com/catalog/product/view/id/{prod_id}"

            for attempt in range(1, MAX_RETRIES + 1):
                # Organic delays: slows down the overall Request-Per-Minute rate
                await asyncio.sleep(random.uniform(1.0, 2.5))

                user_agents = [
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0",
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15"
                ]

                headers = {
                    "authority": "www.glamira.com",
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "accept-language": "en-US,en;q=0.9",
                    "cache-control": "no-cache",
                    "sec-ch-ua": '"Not/A)Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"Windows"',
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "none",
                    "sec-fetch-user": "?1",
                    "upgrade-insecure-requests": "1",
                    "user-agent": random.choice(user_agents)
                }

                try:
                    response = await session.get(url, headers=headers, timeout=15)

                    # If we catch a 403/429 rate limit block, take an aggressive temporary cool-down break
                    if response.status_code in [403, 429]:
                        if attempt < MAX_RETRIES:
                            # Back off heavily (e.g., wait 10 seconds, then 20 seconds)
                            await asyncio.sleep(attempt * 10)
                            continue

                    if response.status_code != 200:
                        if attempt == MAX_RETRIES:
                            log_error(prod_id, f"HTTP {response.status_code}")
                            stats["errors"] += 1
                        continue

                    # --- BEAUTIFUL SOUP PARSING ---
                    soup = BeautifulSoup(response.text, "html.parser")
                    script_tag = soup.find("script", string=re.compile(r"react_data"))

                    if not script_tag or not script_tag.string:
                        if attempt == MAX_RETRIES:
                            log_error(prod_id, "Layout shift: react_data missing.")
                            stats["errors"] += 1
                        continue

                    script_text = script_tag.string
                    if "react_data" not in script_text:
                        if attempt == MAX_RETRIES:
                            log_error(prod_id, "Script parsing anomaly.")
                            stats["errors"] += 1
                        continue

                    js_part = script_text.split("react_data", 1)[1]
                    react_data = chompjs.parse_js_object(js_part)

                    results.append({
                        "product_id": prod_id,
                        "url": url,
                        "product_price": react_data.get("price") or react_data.get("productPrice") or react_data.get(
                            "initialPrice"),
                        "options_details": react_data.get("options") or react_data.get(
                            "configurableAttributes") or react_data.get("configurable")
                    })

                    stats["success"] += 1
                    break

                except Exception as e:
                    if attempt == MAX_RETRIES:
                        log_error(prod_id, f"Exception: {str(e)}")
                        stats["errors"] += 1
                    else:
                        await asyncio.sleep(attempt * 5)

            processed_count += 1
            pbar.update(1)
            pbar.set_description(f"Scraped: {stats['success']:,} | Errors: {stats['errors']:,}")
            queue.task_done()

    finally:
        if session:
            await session.close()


def log_error(prod_id, reason):
    with open(ERROR_FILE, "a", encoding="utf-8") as f:
        f.write(f"ID: {prod_id} | Reason: {reason}\n")


async def main():
    if not os.path.exists(INPUT_FILE):
        print(f"[-] Critical Error: Source file '{INPUT_FILE}' not found.")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        product_ids = json.load(f)

    total_ids = len(product_ids)

    print("=" * 60)
    print("   ANTI-RATE LIMIT ASYNCIO POOL + SESSION CYCLING ENGINE    ")
    print("=" * 60)
    print(f"[+] Loaded {total_ids:,} target product IDs.")
    print(f"[+] Worker pool tuned down to {NUM_WORKERS} concurrent processes.")
    print(f"[+] Session recycling active every {SESSION_CYCLE_LIMIT} operations.")
    print("Beginning crawl execution sequence...\n")

    with open(ERROR_FILE, "w", encoding="utf-8") as f:
        f.write("--- FAILED/MISSING PRODUCT IDS ---\n")

    results = []
    stats = {"success": 0, "errors": 0}

    queue = asyncio.Queue()
    for prod_id in product_ids:
        await queue.put(prod_id)

    with tqdm(total=total_ids, desc="Scraped: 0 | Errors: 0", unit="page") as pbar:
        workers = []
        for i in range(NUM_WORKERS):
            task = asyncio.create_task(worker(i, queue, pbar, results, stats))
            workers.append(task)

        await queue.join()

        for _ in range(NUM_WORKERS):
            await queue.put(None)

        await asyncio.gather(*workers)

    print(f"\n[+] Processing completed!")
    print(f"    - Successfully Scraped: {stats['success']:,}")
    print(f"    - Extraction Failures:  {stats['errors']:,}")
    print(f"[+] Saving compiled collection to {OUTPUT_FILE}...")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4, ensure_ascii=False)
    print("[+] Complete. Pipeline ended successfully.")


if __name__ == "__main__":
    asyncio.run(main())