# Project 5 quick guide:

### First, you need to have the Glamira dataset and IP2LOCATION-LITE-DB5.BIN file downloaded.

### After that run the `dictionary-nator.py` to get the data from the local MongoDB and transfer it to a json file.
```commandline
python dictionary-nator.py
```

### Run the `ip-location.py` to get the IP's location of all the IPs inside that newly generated json file named `mongodb_large_export.json`. It should return a `ip_locations.csv` contains the IP address and it's location.
```commandline
python ip-location.py
```

### For the products information crawler, first run the `filter-id.py` to filter out the selected IDs, then run the `crawling.py` to start crawling product's information of each filtered IDs.