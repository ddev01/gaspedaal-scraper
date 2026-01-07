#!/usr/bin/env python3
"""
Web scraper for gaspedaal.nl to extract car listings.
Scrapes gasoline car listings with specific filters applied.
"""

import requests
from bs4 import BeautifulSoup
import json
from typing import List, Dict
import time
import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse


class GaspedaalScraper:
	"""Scraper for gaspedaal.nl car listings."""
	
	def __init__(self, url: str, exclude_keywords: List[str] = None, exclude_models: List[str] = None, exclude_body_types: List[str] = None):
		"""
		Initialize the scraper with a target URL.
		
		Args:
			url: The URL to scrape
			exclude_keywords: List of keywords to exclude (default: ['schade', 'defect', 'sloop'])
			exclude_models: List of model names to exclude (case-insensitive)
			exclude_body_types: List of body types to exclude (e.g., ['MPV'])
		"""
		self.url = url
		self.session = requests.Session()
		self.session.headers.update({
			'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
			'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
			'Accept-Language': 'en-US,en;q=0.5',
			'Accept-Encoding': 'gzip, deflate, br',
			'Connection': 'keep-alive',
			'Upgrade-Insecure-Requests': '1',
		})
		# Parse URL filters to determine which fields to exclude
		self.filters = self._parse_url_filters(url)
		# Parse all URL parameters for metadata
		self.all_filters = self._parse_all_filters(url)
		# Filter settings
		self.exclude_keywords = exclude_keywords if exclude_keywords is not None else ['schade', 'defect', 'sloop']
		self.exclude_models = [m.lower() for m in (exclude_models or [])]
		self.exclude_body_types = [bt.lower() for bt in (exclude_body_types or [])]
	
	def fetch_page(self, url: str = None) -> requests.Response:
		"""
		Fetch the HTML content from the target URL.
		
		Args:
			url: Optional URL to fetch. If not provided, uses self.url
		
		Returns:
			Response object from requests
			
		Raises:
			requests.RequestException: If the request fails
		"""
		target_url = url or self.url
		try:
			response = self.session.get(target_url, timeout=30)
			response.raise_for_status()
			return response
		except requests.RequestException as e:
			print(f"Error fetching page: {e}")
			raise
	
	def get_total_pages(self, html: str) -> int:
		"""
		Extract the total number of pages from the pagination element.
		
		Args:
			html: HTML content as string
			
		Returns:
			Total number of pages, or 1 if pagination not found
		"""
		soup = BeautifulSoup(html, 'html.parser')
		
		# Find pagination element
		pagination = soup.find('nav', {'data-testid': 'pagination'})
		if not pagination:
			return 1
		
		# Try to extract from aria-label: "Paginanavigatie voor pagina 1 van 8"
		aria_label = pagination.get('aria-label', '')
		if 'van' in aria_label:
			try:
				# Extract number after "van"
				parts = aria_label.split('van')
				if len(parts) > 1:
					# Extract the last number
					numbers = re.findall(r'\d+', parts[1])
					if numbers:
						return int(numbers[-1])
			except (ValueError, IndexError):
				pass
		
		# Fallback: find the highest page number from links
		page_links = pagination.find_all('a', href=True)
		max_page = 1
		for link in page_links:
			href = link.get('href', '')
			# Look for page parameter in URL
			if 'page=' in href:
				try:
					match = re.search(r'page=(\d+)', href)
					if match:
						page_num = int(match.group(1))
						max_page = max(max_page, page_num)
				except (ValueError, AttributeError):
					pass
		
		return max_page if max_page > 1 else 1
	
	def build_page_url(self, page: int) -> str:
		"""
		Build URL with page parameter.
		
		Args:
			page: Page number (1-indexed)
			
		Returns:
			URL with page parameter added
		"""
		parsed = urlparse(self.url)
		query_params = parse_qs(parsed.query)
		
		# Add or update page parameter
		query_params['page'] = [str(page)]
		
		# Rebuild URL
		new_query = urlencode(query_params, doseq=True)
		new_parsed = parsed._replace(query=new_query)
		return urlunparse(new_parsed)
	
	def _parse_url_filters(self, url: str) -> Dict[str, str]:
		"""
		Parse URL to extract filter parameters.
		
		Args:
			url: The URL to parse
			
		Returns:
			Dictionary mapping filter types to their values
		"""
		filters = {}
		parsed = urlparse(url)
		query_params = parse_qs(parsed.query)
		
		# Map URL parameters to field names
		# brnst = fuel type (BENZINE, DIESEL, etc.)
		if 'brnst' in query_params:
			values = query_params['brnst'][0].split(',')
			if len(values) == 1:
				# Map to display value
				fuel_map = {
					'BENZINE': 'Benzine',
					'DIESEL': 'Diesel',
					'ELEKTRISCH': 'Elektrisch',
					'HYBRID': 'Hybrid',
					'LPG': 'LPG'
				}
				filters['fuel'] = fuel_map.get(values[0].upper(), values[0])
		
		# trns = transmission (HANDMATIG = Handgeschakeld, AUTOMAAT = Automaat)
		if 'trns' in query_params:
			values = query_params['trns'][0].split(',')
			if len(values) == 1:
				trans_map = {
					'HANDMATIG': 'M',
					'AUTOMAAT': 'A',
					'CVT': 'CVT'
				}
				filters['trans'] = trans_map.get(values[0].upper(), values[0])
		
		# crs = body type (comma-separated)
		if 'crs' in query_params:
			values = query_params['crs'][0].split(',')
			if len(values) == 1:
				body_map = {
					'HATCHBACK': 'HB',
					'MPV': 'MPV',
					'SUV': 'SUV',
					'SEDAN': 'SD',
					'STATIONWAGON': 'SW',
					'CABRIOLET': 'CB',
					'SUV / TERREINWAGEN': 'SUV',
					'BEDRIJFSWAGENS': 'BV'
				}
				filters['body'] = body_map.get(values[0].upper(), values[0])
		
		# drn = number of doors
		if 'drn' in query_params:
			values = query_params['drn'][0].split(',')
			if len(values) == 1:
				filters['doors'] = int(values[0])
		
		# Check path for fuel type or color (e.g., /benzine, /diesel, /blauw, /rood, etc.)
		path_parts = [p for p in parsed.path.split('/') if p]
		if path_parts:
			first_path = path_parts[0].lower()
			
			# Fuel type from path
			fuel_path_map = {
				'benzine': 'Benzine',
				'diesel': 'Diesel',
				'elektrisch': 'Elektrisch',
				'hybrid': 'Hybrid',
				'lpg': 'LPG'
			}
			if first_path in fuel_path_map:
				filters['fuel'] = fuel_path_map[first_path]
			else:
				# Color from path
				color_map = {
					'blauw': 'Blauw',
					'rood': 'Rood',
					'zwart': 'Zwart',
					'wit': 'Wit',
					'grijs': 'Grijs',
					'bruin': 'Bruin',
					'beige': 'Beige',
					'groen': 'Groen',
					'geel': 'Geel',
					'zilver': 'Zilver'
				}
				if first_path in color_map:
					filters['color'] = color_map[first_path]
		
		return filters
	
	def _parse_all_filters(self, url: str) -> Dict:
		"""
		Parse URL to extract ALL filter parameters for metadata.
		This includes range filters (min/max) and sort order.
		
		Args:
			url: The URL to parse
			
		Returns:
			Dictionary with all applied filters
		"""
		all_filters = {}
		parsed = urlparse(url)
		query_params = parse_qs(parsed.query)
		
		# Build year minimum
		if 'bmin' in query_params:
			try:
				all_filters['year_min'] = int(query_params['bmin'][0])
			except ValueError:
				pass
		
		# Price maximum
		if 'pmax' in query_params:
			try:
				all_filters['price_max'] = int(query_params['pmax'][0])
			except ValueError:
				pass
		
		# Kilometers maximum
		if 'kmax' in query_params:
			try:
				all_filters['km_max'] = int(query_params['kmax'][0])
			except ValueError:
				pass
		
		# Power minimum
		if 'vmin' in query_params:
			try:
				all_filters['power_min'] = int(query_params['vmin'][0])
			except ValueError:
				pass
		
		# Sort order
		if 'srt' in query_params:
			srt = query_params['srt'][0]
			sort_map = {
				'pr-a': 'price_asc',
				'pr-d': 'price_desc',
				'df-a': 'relevance',
				'km-a': 'km_asc',
				'km-d': 'km_desc'
			}
			all_filters['sort'] = sort_map.get(srt, srt)
		
		# Fuel type (from query or path)
		if 'brnst' in query_params:
			values = query_params['brnst'][0].split(',')
			if len(values) == 1:
				fuel_map = {
					'BENZINE': 'Benzine',
					'DIESEL': 'Diesel',
					'ELEKTRISCH': 'Elektrisch',
					'HYBRID': 'Hybrid',
					'LPG': 'LPG'
				}
				all_filters['fuel'] = fuel_map.get(values[0].upper(), values[0])
		
		# Check path for fuel type
		path_parts = [p for p in parsed.path.split('/') if p]
		if path_parts and 'fuel' not in all_filters:
			first_path = path_parts[0].lower()
			fuel_path_map = {
				'benzine': 'Benzine',
				'diesel': 'Diesel',
				'elektrisch': 'Elektrisch',
				'hybrid': 'Hybrid',
				'lpg': 'LPG'
			}
			if first_path in fuel_path_map:
				all_filters['fuel'] = fuel_path_map[first_path]
		
		# Transmission
		if 'trns' in query_params:
			values = query_params['trns'][0].split(',')
			if len(values) == 1:
				trans_map = {
					'HANDMATIG': 'M',
					'AUTOMAAT': 'A',
					'CVT': 'CVT'
				}
				all_filters['trans'] = trans_map.get(values[0].upper(), values[0])
		
		# Body type
		if 'crs' in query_params:
			values = query_params['crs'][0].split(',')
			body_map = {
				'HATCHBACK': 'HB',
				'MPV': 'MPV',
				'SUV': 'SUV',
				'SEDAN': 'SD',
				'STATIONWAGON': 'SW',
				'CABRIOLET': 'CB',
				'SUV / TERREINWAGEN': 'SUV',
				'BEDRIJFSWAGENS': 'BV'
			}
			if len(values) == 1:
				all_filters['body'] = body_map.get(values[0].upper(), values[0])
			else:
				all_filters['body'] = [body_map.get(v.upper(), v) for v in values]
		
		# Doors
		if 'drn' in query_params:
			values = query_params['drn'][0].split(',')
			if len(values) == 1:
				all_filters['doors'] = int(values[0])
			else:
				all_filters['doors'] = [int(v) for v in values]
		
		# Color from path
		if path_parts:
			first_path = path_parts[0].lower()
			color_map = {
				'blauw': 'Blauw',
				'rood': 'Rood',
				'zwart': 'Zwart',
				'wit': 'Wit',
				'grijs': 'Grijs',
				'bruin': 'Bruin',
				'beige': 'Beige',
				'groen': 'Groen',
				'geel': 'Geel',
				'zilver': 'Zilver'
			}
			fuel_path_map = {
				'benzine': 'Benzine',
				'diesel': 'Diesel',
				'elektrisch': 'Elektrisch',
				'hybrid': 'Hybrid',
				'lpg': 'LPG'
			}
			if first_path in color_map and first_path not in fuel_path_map:
				all_filters['color'] = color_map[first_path]
		
		return all_filters
	
	def parse_listings(self, html: str, filter_excluded: bool = False) -> List[Dict]:
		"""
		Parse HTML content to extract car listing information.
		
		Args:
			html: HTML content as string
			filter_excluded: If True, exclude listings based on filters. If False, return all listings.
			
		Returns:
			List of dictionaries containing car listing data
		"""
		soup = BeautifulSoup(html, 'html.parser')
		listings = []
		
		# Find all listing items with data-testid="occasion-item" in the entire document
		# This ensures we don't miss any listings that might be outside the main container
		listing_items = soup.find_all(attrs={'data-testid': 'occasion-item'})
		
		# Process each listing item
		for item in listing_items:
			listing = self._extract_listing_data(item)
			if not listing:
				continue
			
			# Filter out listings with excluded keywords if requested
			if filter_excluded and self._should_exclude_listing(listing):
				continue
			
			listings.append(listing)
		
		return listings
	
	def _should_exclude_listing(self, listing: Dict) -> bool:
		"""
		Check if a listing should be excluded based on keywords, models, or body types.
		
		Args:
			listing: Listing dictionary
			
		Returns:
			True if listing should be excluded, False otherwise
		"""
		name = listing.get('name', '').lower()
		
		# Check for excluded keywords in the name
		for keyword in self.exclude_keywords:
			if keyword.lower() in name:
				return True
		
		# Check for excluded models in the name
		for model in self.exclude_models:
			if model in name:
				return True
		
		# Check for excluded body types
		body = listing.get('body', '').lower()
		if body:
			for exclude_body in self.exclude_body_types:
				if exclude_body in body:
					return True
		
		return False
	
	def _extract_listing_data(self, item_element) -> Dict:
		"""
		Extract data from a single listing HTML element.
		
		Args:
			item_element: BeautifulSoup element with data-testid="occasion-item"
			Can be either an <a> tag or a <div> tag
			
		Returns:
			Dictionary with extracted listing data
		"""
		listing = {}
		
		# Extract link - for <a> tags, get href directly
		# For <div> tags, look for an <a> tag inside
		href = item_element.get('href', '')
		if not href and item_element.name != 'a':
			# If it's not an <a> tag, look for an <a> tag inside
			link_elem = item_element.find('a', href=True)
			if link_elem:
				href = link_elem.get('href', '')
		
		if href:
			# Remove query parameters from the URL
			if '?' in href:
				href = href.split('?')[0]
			
			# Extract just the path if it's a full URL
			if not href.startswith('/'):
				parsed = urlparse(href)
				href = parsed.path
			
			# Extract ID from path like /api/proxy/redirect/vehicle/191757641
			# Extract the last number from the path
			id_match = re.search(r'/(\d+)(?:\?|$)', href)
			if id_match:
				listing['id'] = int(id_match.group(1))
			else:
				# Fallback: try to find any number in the path
				fallback_match = re.search(r'(\d+)', href)
				if fallback_match:
					listing['id'] = int(fallback_match.group(1))
		
		# Extract title from h2 with class isOccTitle
		title_elem = item_element.find('h2', class_=lambda x: x and 'isOccTitle' in x)
		if title_elem:
			listing['name'] = title_elem.get_text(strip=True)
		
		# Extract price from div with data-testid='price'
		price_elem = item_element.find('div', {'data-testid': 'price'})
		if price_elem:
			price_text = price_elem.get_text(strip=True)
			# Extract numeric value, remove €, dots, and spaces (e.g., "€ 1.995" -> 1995)
			price_num = re.search(r'([\d.]+)', price_text.replace('€', '').replace(',', '.'))
			if price_num:
				price_value = price_num.group(1).replace('.', '').strip()
				if price_value:
					listing['price'] = int(price_value)
		
		# Extract year and mileage from spans
		# They appear in format: "Bouwjaar: 2014" and "Km.stand: 138.570 km"
		spans = item_element.find_all('span')
		for span in spans:
			text = span.get_text(strip=True)
			parent_text = span.parent.get_text(strip=True) if span.parent else ''
			
			# Check if this span contains year (usually just a number like "2014")
			if text.isdigit() and len(text) == 4 and '2000' <= text <= '2030':
				if 'Bouwjaar' in parent_text:
					listing['year'] = int(text)
			
			# Check for mileage (contains "km") - store as integer without unit
			if 'km' in text.lower():
				if 'Km.stand' in parent_text or 'km' in text.lower():
					# Extract number, remove dots and "km", e.g., "138.570 km" -> 138570
					km_num = re.search(r'([\d.]+)', text)
					if km_num:
						km_value = km_num.group(1).replace('.', '').strip()
						if km_value:
							listing['mileage'] = int(km_value)
		
		# Extract details from spans with bg-zircon class
		# These contain: Benzine, 998cc, 74kW, Handgeschakeld, Hatchback, Bruin, 5-deurs
		detail_spans = item_element.find_all('span', class_=lambda x: x and 'bg-zircon' in ' '.join(x) if isinstance(x, list) else 'bg-zircon' in str(x))
		for span in detail_spans:
			text = span.get_text(strip=True)
			if not text:
				continue
			
			# Fuel - skip if filtered to single value
			if text in ['Benzine', 'Diesel', 'Elektrisch', 'Hybrid', 'LPG']:
				if 'fuel' not in self.filters:
					listing['fuel'] = text
			# Engine size - store as integer without unit
			elif 'cc' in text.lower():
				cc_num = re.search(r'(\d+)', text)
				if cc_num:
					listing['eng'] = int(cc_num.group(1))
			# Power - store as integer without unit
			elif 'kW' in text:
				kw_num = re.search(r'(\d+)', text)
				if kw_num:
					listing['power'] = int(kw_num.group(1))
			# Transmission - skip if filtered to single value, abbreviate
			elif text in ['Handgeschakeld', 'Automaat', 'CVT']:
				if 'trans' not in self.filters:
					trans_map = {
						'Handgeschakeld': 'M',
						'Automaat': 'A',
						'CVT': 'CVT'
					}
					listing['trans'] = trans_map.get(text, text)
			# Body type - skip if filtered to single value, abbreviate
			elif text in ['Hatchback', 'MPV', 'SUV', 'Sedan', 'Stationwagon', 'Cabriolet', 'SUV / Terreinwagen', 'Bedrijfswagens']:
				if 'body' not in self.filters:
					body_map = {
						'Hatchback': 'HB',
						'MPV': 'MPV',
						'SUV': 'SUV',
						'Sedan': 'SD',
						'Stationwagon': 'SW',
						'Cabriolet': 'CB',
						'SUV / Terreinwagen': 'SUV',
						'Bedrijfswagens': 'BV'
					}
					listing['body'] = body_map.get(text, text)
			# Color - skip if filtered to single value
			elif text in ['Bruin', 'Grijs', 'Zwart', 'Wit', 'Blauw', 'Rood', 'Beige', 'Groen', 'Geel', 'Zilver']:
				if 'color' not in self.filters:
					listing['color'] = text
			# Doors - skip if filtered to single value, strip "-deurs" suffix
			elif 'deurs' in text.lower() or 'deuren' in text.lower():
				if 'doors' not in self.filters:
					# Extract just the number, e.g., "5-deurs" -> 5
					door_num = re.search(r'(\d+)', text)
					if door_num:
						listing['doors'] = int(door_num.group(1))
		
		# Extract location - store as array [city, region]
		# Location appears in a div with text like "Dinxperlo (GE)"
		location_divs = item_element.find_all('div', class_=lambda x: x and 'mb-4' in ' '.join(x) if isinstance(x, list) else 'mb-4' in str(x))
		for div in location_divs:
			location_text = div.get_text(strip=True)
			if location_text and '(' in location_text and len(location_text) < 100:
				# Parse "City (Region)" into ["City", "Region"]
				parts = location_text.split('(')
				if len(parts) == 2:
					city = parts[0].strip()
					region = parts[1].rstrip(')').strip()
					listing['loc'] = [city, region]
				else:
					listing['loc'] = [location_text]
				break
		
		return listing
	
	def print_configuration(self):
		"""Print a nice formatted configuration summary."""
		print("\n" + "="*70)
		print("🚗 GASPEDAAL SCRAPER - CONFIGURATION")
		print("="*70)
		
		# Print applied filters
		if self.all_filters:
			print("\n📋 APPLIED FILTERS:")
			print("-" * 70)
			for key, value in sorted(self.all_filters.items()):
				# Format key nicely
				key_display = key.replace('_', ' ').title()
				if isinstance(value, list):
					value_display = ', '.join(str(v) for v in value)
				else:
					value_display = str(value)
				print(f"  • {key_display:20s}: {value_display}")
		else:
			print("\n📋 APPLIED FILTERS: None")
		
		# Print excluded keywords
		if self.exclude_keywords:
			print("\n🚫 EXCLUDED KEYWORDS:")
			print("-" * 70)
			for keyword in self.exclude_keywords:
				print(f"  • {keyword}")
		else:
			print("\n🚫 EXCLUDED KEYWORDS: None")
		
		# Print excluded models
		if self.exclude_models:
			print("\n🚫 EXCLUDED MODELS:")
			print("-" * 70)
			for model in self.exclude_models:
				print(f"  • {model.title()}")
		else:
			print("\n🚫 EXCLUDED MODELS: None")
		
		# Print excluded body types
		if self.exclude_body_types:
			print("\n🚫 EXCLUDED BODY TYPES:")
			print("-" * 70)
			for body_type in self.exclude_body_types:
				print(f"  • {body_type.upper()}")
		else:
			print("\n🚫 EXCLUDED BODY TYPES: None")
		
		print("="*70 + "\n")
	
	def scrape(self, all_pages: bool = False) -> List[Dict]:
		"""
		Main method to scrape the page(s) and return listings.
		
		Args:
			all_pages: If True, scrape all pages. If False, only scrape the first page.
		
		Returns:
			List of car listing dictionaries
		"""
		all_listings = []
		excluded_count = 0
		
		# Fetch first page to get total pages
		print("📡 Fetching initial page...")
		response = self.fetch_page()
		
		# Get total number of pages
		total_pages = self.get_total_pages(response.text)
		
		# Determine which pages to scrape
		if all_pages:
			pages_to_scrape = range(1, total_pages + 1)
			print(f"📄 Found {total_pages} page(s), scraping all pages...\n")
		else:
			pages_to_scrape = [1]
			print(f"📄 Found {total_pages} page(s), scraping first page only...\n")
		
		# Scrape each page
		for page_num in pages_to_scrape:
			if page_num == 1:
				# Use already fetched response for page 1
				html = response.text
			else:
				# Fetch other pages
				print(f"📡 Fetching page {page_num}/{total_pages}...")
				page_url = self.build_page_url(page_num)
				response = self.fetch_page(page_url)
				html = response.text
			
			# Parse listings (without filtering so we can track exclusions)
			raw_listings = self.parse_listings(html, filter_excluded=False)
			page_excluded = 0
			
			# Filter listings and count exclusions
			for listing in raw_listings:
				if self._should_exclude_listing(listing):
					page_excluded += 1
					excluded_count += 1
				else:
					all_listings.append(listing)
			
			# Print progress
			page_found = len(raw_listings) - page_excluded
			if all_pages:
				print(f"  ✓ Page {page_num}/{total_pages}: {page_found} listings found" + 
				      (f" ({page_excluded} excluded)" if page_excluded > 0 else ""))
			else:
				print(f"  ✓ Found {page_found} listings" + 
				      (f" ({page_excluded} excluded)" if page_excluded > 0 else ""))
			
		# Be polite: add a small delay between requests
		if page_num < total_pages and all_pages:
			time.sleep(1)
		
		# Print summary
		print("\n" + "="*70)
		print("📊 SCRAPING SUMMARY")
		print("="*70)
		print(f"  ✓ Total listings found: {len(all_listings)}")
		if excluded_count > 0:
			print(f"  ✗ Excluded listings: {excluded_count}")
		print("="*70 + "\n")
		
		return all_listings
	
	def save_to_json(self, listings: List[Dict], filename: str = 'listings.json'):
		"""
		Save listings to a JSON file in compact format to minimize token usage.
		Includes metadata with applied filters at the beginning.
		
		Args:
			listings: List of listing dictionaries
			filename: Output filename
		"""
		# Build metadata with applied filters (all filters, not just single-value ones)
		output = {
			'_meta': {
				'applied_filters': self.all_filters.copy() if self.all_filters else {}
			},
			'listings': listings
		}
		
		with open(filename, 'w', encoding='utf-8') as f:
			json.dump(output, f, separators=(',', ':'), ensure_ascii=False)
	
	def print_listings(self, listings: List[Dict]):
		"""
		Print listings to console in a readable format.
		
		Args:
			listings: List of listing dictionaries
		"""
		for i, listing in enumerate(listings, 1):
			print(f"\n--- Listing {i} ---")
			for key, value in listing.items():
				print(f"{key.capitalize()}: {value}")


def main():
	"""Main function to run the scraper."""
	import sys
	
	url = "https://www.gaspedaal.nl/benzine?bmin=2010&pmax=5000&kmax=140000&vmin=82&klr=BLAUW,GROEN,ROOD,WIT,ZWART&srt=pr-a"
	
	# Check if --all-pages flag is provided
	all_pages = '--all-pages' in sys.argv or '-a' in sys.argv
	
	# Default excluded models based on smaakprofiel:
	# - Bolle, "ei-achtige" vormen die niet bevalen
	exclude_models = [
		'c1',           # Citroën C1 (specifiek genoemd)
		'208',          # Peugeot 208
		'mazda 2',      # Mazda 2
		'jazz',         # Honda Jazz
		'i20',          # Hyundai i20
		'fabia',        # Skoda Fabia
		'punto',        # Fiat Punto (al aanwezig)
		'astra'         # Opel Astra (al aanwezig)
	]
	
	# Exclude MPV body types (gezinsauto-uitstraling)
	exclude_body_types = ['mpv']
	
	scraper = GaspedaalScraper(
		url, 
		exclude_models=exclude_models,
		exclude_body_types=exclude_body_types
	)
	
	# Print configuration
	scraper.print_configuration()
	
	try:
		listings = scraper.scrape(all_pages=all_pages)
		
		if listings:
			print("💾 Saving listings to listings.json...")
			scraper.save_to_json(listings)
			print(f"✅ Successfully saved {len(listings)} listings to listings.json\n")
		else:
			print("⚠️  No listings found. Saving raw HTML for inspection...")
			# Save raw HTML for inspection if no listings found
			response = scraper.fetch_page()
			with open('debug.html', 'w', encoding='utf-8') as f:
				f.write(response.text)
			print("✅ Saved debug.html\n")
	
	except Exception as e:
		print(f"An error occurred: {e}")
		import traceback
		traceback.print_exc()


if __name__ == "__main__":
	main()

