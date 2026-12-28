# Church Finder

An interactive map of Protestant churches within 50 miles of Dallas–Fort Worth, Houston, Austin and San Antonio, filtered by what each church says about Scripture, service times, age groups, community and interests.

## How it works
1. `crawler/places.py` lists churches from [Overture Maps](https://docs.overturemaps.org/guides/places) open data.
2. `crawler/crawl.py` reads a few pages from each church's website. It obeys `robots.txt` and reads one page at a time per site.
3. `crawler/extract.py` finds beliefs, service times and ministries by matching wording. `crawler/build.py` saves one file per metro area in `site/data/`, so visitors only download the areas they search.
4. `site/` is a static page. GitHub Pages hosts it, and `.github/workflows/site.yml` refreshes the data monthly.

## Scripture labels
| Label | Meaning |
|---|---|
| Says infallible or inerrant | The website uses that wording, or "without error", about the Bible |
| Says final authority | The website calls the Bible the final, supreme or only authority or rule |
| Likely, by affiliation | The website names a body whose doctrine says so, such as the Southern Baptist Convention |
| Not found | No wording found, or the website could not be read. This does not mean the church disagrees |

## Limits
- Matching is automatic and makes mistakes. Confirm times and beliefs with the church.
- Sites that block crawlers or need JavaScript to show text cannot be read.
- Distances are straight-line miles, not driving miles.
- An address that isn't a known ZIP code or city is sent to OpenStreetMap's Nominatim service to be located. Saved churches stay in the visitor's browser.

## Run it locally
```
pip install -r requirements.txt
python crawler/places.py
python crawler/crawl.py
python crawler/build.py
python -m http.server 8137 --directory site
```
To cover another area, add it to `regions` in `config.json` and run these again.

## Publish on GitHub
Push to a repository's `main` branch, then choose **Settings → Pages → Source: GitHub Actions**.
Place data comes from Overture Maps, map tiles from OpenStreetMap contributors.
