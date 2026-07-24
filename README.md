# Job Scanner

A Python tool that automatically scrapes job postings from a list of URLs and uses Google's Gemini AI to determine if they are valid job postings.

## Setup
1. Create `api_key.txt` and place your Gemini API key inside it.
2. Put your URLs in `links.txt`, one per line.
3. Install requirements: `pip install -r requirements.txt`
4. Run: `python job_parser.py`

Results are saved to `results.txt`.
