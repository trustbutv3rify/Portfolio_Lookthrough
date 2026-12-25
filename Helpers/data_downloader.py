import requests
import zipfile
from pathlib import Path
from datetime import datetime

SEC_HEADERS = {
    "User-Agent": "PortfolioLookThrough contact@example.com", #<---- Put your contact email here
    "Accept-Encoding": "gzip, deflate",
    "Host": "www.sec.gov",
}

class SECDownloader:
    """
    Handles interactions with the SEC website to download NPORT and Series Class files.
    """
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.sec_edgar_dir = self.base_dir / "SEC_EDGAR"
        self.temp_extract_path = self.sec_edgar_dir / "extracted_data"
        self.sec_edgar_dir.mkdir(parents=True, exist_ok=True)

    def download_series_class(self) -> Path:
        """Downloads the investment-company-series-class CSV."""
        year = datetime.now().year
        filename = f"investment-company-series-class-{year}.csv"
        url = f"https://www.sec.gov/files/investment/data/other/investment-company-series-class-information/{filename}"
        dest_path = self.sec_edgar_dir / filename

        if dest_path.exists():
            print(f"File already exists: {dest_path}")
            return dest_path

        print(f"Downloading Series Class file: {url}")
        response = requests.get(url, headers=SEC_HEADERS, timeout=120)
        if response.status_code == 200:
            with open(dest_path, 'wb') as f:
                f.write(response.content)
            return dest_path
        else:
            raise Exception(f"Failed to download Series Class. Status Code: {response.status_code}")

    def _get_current_quarter(self) -> str:
        """Calculates the current quarter identifier (e.g., 2026q4)."""
        now = datetime.now()
        quarter = (now.month - 1) // 3 + 1
        return f"{now.year}q{quarter}"

    def _get_previous_quarter(self, quarter_str: str) -> str:
        """
        Calculates the identifier for the previous quarter.
        Example: '2026q4' -> '2026q3', '2026q1' -> '2025q4'
        """
        # Standard format is YYYYqN (e.g., 2026q4)
        year = int(quarter_str[:4])
        # Extract the number after 'q'
        q_num = int(quarter_str.split('q')[1])
        
        if q_num > 1:
            return f"{year}q{q_num-1}"
        else:
            return f"{year-1}q4"

    def download_nport_zip(self) -> Path:
        """
        Downloads and extracts the NPORT ZIP file for the current quarter,
        falling back to previous quarters if a 404 is encountered.
        """
        target_q = self._get_current_quarter()
        base_url = "https://www.sec.gov/files/dera/data/form-n-port-data-sets/"
        
        # Try the current quarter, then fall back up to 4 times
        for attempt in range(5):
            filename = f"{target_q.lower()}_nport.zip"
            url = f"{base_url}{filename}"
            dest_path = self.sec_edgar_dir / filename
            
            if dest_path.exists():
                print(f"Local ZIP found: {dest_path}")
                return dest_path
            
            print(f"Attempting to download (Attempt {attempt+1}): {url}")
            response = requests.get(url, headers=SEC_HEADERS, timeout=120)
            
            if response.status_code == 200:
                with open(dest_path, 'wb') as f:
                    f.write(response.content)
                print(f"Successfully downloaded: {filename}")
                return dest_path
            elif response.status_code == 404:
                print(f"404 Error for {filename}. Trying fallback...")
                if attempt < 4:
                    target_q = self._get_previous_quarter(target_q)
                else:
                    raise Exception(f"Failed to find NPORT ZIP for {target_q} or any previous quarters.")
            else:
                raise Exception(f"Failed to download from SEC. Status Code: {response.status_code}")

    def extract_nport_zip(self, zip_path: Path) -> Path:
        """Extracts the NPORT zip file."""
        if self.temp_extract_path.exists():
            print(f"Data already exists in {self.temp_extract_path}. Skipping extraction.")
        else:
            self.temp_extract_path.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(self.temp_extract_path)
            print("Extraction complete.")
        
        return self.temp_extract_path
