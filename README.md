# Gaspedaal.nl Web Scraper

A Python web scraper for extracting car listings from gaspedaal.nl with advanced filtering capabilities.

## Setup

1. Create a virtual environment:
```bash
python3 -m venv venv
```

2. Activate the virtual environment:
   - On macOS/Linux:
   ```bash
   source venv/bin/activate
   ```
   - On Windows:
   ```bash
   venv\Scripts\activate
   ```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Scrape First Page Only
Run the scraper to get listings from the first page:
```bash
python scraper.py
```

### Scrape All Pages
To scrape all pages of results, use the `--all-pages` flag:
```bash
python scraper.py --all-pages
```
or the short form:
```bash
python scraper.py -a
```

## Features

### Filtering & Exclusion
The scraper supports multiple filtering mechanisms:

- **URL-based Filters**: Automatically parses filters from the gaspedaal.nl URL (year, price, mileage, power, fuel type, transmission, body type, color, etc.)
- **Keyword Exclusion**: Excludes listings containing specific keywords (default: 'schade', 'defect', 'sloop')
- **Model Exclusion**: Excludes specific car models (case-insensitive)
- **Body Type Exclusion**: Excludes specific body types (e.g., MPV)

### Progress Output
The scraper provides detailed progress information:
- **Configuration Display**: Shows all applied filters and exclusion rules at startup
- **Page Progress**: Shows which page is being scraped and how many listings were found
- **Exclusion Tracking**: Displays how many listings were excluded per page
- **Summary**: Final statistics with total listings found and excluded

### Output Format
Results are saved in JSON format to `listings.json` with metadata:
```json
{
  "_meta": {
    "applied_filters": {
      "year_min": 2010,
      "price_max": 5000,
      "km_max": 140000,
      "power_min": 82,
      "fuel": "Benzine",
      "sort": "price_asc"
    }
  },
  "listings": [...]
}
```

## Extracted Data

For each listing, the scraper extracts:
- **ID**: Unique listing identifier
- **Name**: Full car title/description
- **Price**: Numeric price value
- **Year**: Production year
- **Mileage**: Kilometers driven (as integer)
- **Engine**: Engine size in cc
- **Power**: Power in kW
- **Transmission**: M (Manual), A (Automatic), or CVT
- **Body**: Body type abbreviation (HB, SW, SD, CB, SUV, MPV, BV)
- **Color**: Car color
- **Doors**: Number of doors
- **Location**: Array with [city, region]

## Customization

To customize the scraper, edit the `main()` function in `scraper.py`:

```python
# Change the URL to scrape different filters
url = "https://www.gaspedaal.nl/benzine?bmin=2010&pmax=5000&..."

# Add/remove excluded models
exclude_models = ['c1', '208', 'mazda 2', ...]

# Add/remove excluded body types
exclude_body_types = ['mpv']

# Add/remove excluded keywords
exclude_keywords = ['schade', 'defect', 'sloop']
```

## Technical Details

- **HTML Parsing**: Uses BeautifulSoup to parse HTML structure
- **Pagination Support**: Automatically detects and scrapes multiple pages
- **Rate Limiting**: Includes 1-second delay between page requests
- **Error Handling**: Gracefully handles errors and provides debugging information
- **Browser Headers**: Includes proper User-Agent and headers to mimic browser requests

## Notes

- The scraper includes proper headers to mimic a browser request
- If no listings are found, the raw HTML will be saved to `debug.html` for inspection
- The scraper automatically parses filters from the URL, so you can use any gaspedaal.nl search URL
- Exclusion rules are applied after parsing, so you can see how many listings were filtered out

