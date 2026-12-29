# Portfolio Lookthrough Tool

A desktop application built with Python and Tkinter to automate the analysis of NPORT data from the SEC EDGAR database based on the provided input symbols. This tool fetches current NPORT filings, matches fund series via CSV input, and recursively drills down ("looks through") into underlying holdings to generate a detailed family tree of assets per fund.

*Note: This program was made with assistance from AI.*

![Main GUI](FundLookthrough_Screenshot.png)

## 🚀 Features

- **Automated Data Fetching:** Downloads latest Series Class and NPORT zip files directly from `www.sec.gov`.
- **Flexible Matching:** Matches funds using Symbol normalization, allowing for fuzzy matching via LEI or Asset Name if direct ticker matches fail.
- **Recursive Lookthrough:** Traverses up to a configurable depth (default: 6) into fund holdings, following REITs and other "Fund-of-Funds" structures.
- **Batch Processing:** Generates individual CSV reports for each input symbol plus aggregated flat tables.
- **Cleanup Options:** Automatically removes temporary processing files and deletes downloaded EDGAR archives upon completion.

## 🖥️ GUI Configuration & Options

Upon launching the application, you will see a window with the following controls:

| Control | Description |
| :--- | :--- |
| **Input CSV File** | Browse to select your local CSV file containing fund symbols. The file **must** contain a column named `Symbol`. Supported formats: `.csv`. |
| **Output Directory** | Select the folder where results will be saved. Subfolders (temp_processing) will be created automatically here. |
| **Delete EDGAR files** | *(Checkbox)* If checked, permanently deletes the downloaded `NPORT-...zip` and `.tsv` files after processing to save disk space. |
| **Cleanup intermediate files** | *(Checkbox)* If checked, deletes all temporary `.tsv`, `.csv`, and cache files generated during the lookthrough process in the `temp_processing` folder. |
| **Recursive Depth** | *(Integer Input)* The maximum number of levels deep the tool should drill into fund holdings (e.g., Fund -> REIT -> Property). Default is **3**. Increasing this improves accuracy for complex structures but slows execution. |
| **Append to single flat table** | *(Checkbox)* If checked, after generating individual files, a final flat `FullPortfolio_Lookthough.csv` will be created aggregating all records from the individual symbol files into one master list. |

## 📥 Inputs

### Required File: `input.csv`
A standard CSV file containing at least the following columns:
- `Symbol`: The stock ticker or fund class name (e.g., "VGT", "VTI", "QQQ").
  - *Note:* The tool normalizes text by stripping whitespace and removing non-alphanumeric characters before matching against SEC data.

There is the ability to manually add ticker symbols and their Series ID as key : value pairs into the `Lookthrough.py` file, if desired.  Examples are in the file.

## 📤 Outputs

Depending on the GUI options selected, the following files will be generated in the **Output Directory**:

1. **Individual Symbol Files:** 
   - Format: `{Symbol}.csv`
   - Contains the detailed "family tree" for that specific fund, including Parent Name, Accession Number, Child Details (ISIN, Name, LEI, Weight), and the Path taken to reach the asset.

2. **Symbols_Not_Found.csv** *(Generated only if matches fail)*:
   - Lists symbols from your input CSV that could not be matched against the SEC Series Class data.

3. **FullPortfolio_Lookthough.csv** *(Only if "Append" checkbox is checked)*:
   - A consolidated table merging all holdings found across all input symbols into a single view for export to Excel or BI tools.

4. **temp_processing/** *(Folder, cleaned up based on setting)*:
   - Contains intermediate TSV files and raw downloads before final conversion.

## ⚙️ How It Works (Operation Logic)

1. **Initialization:** The app launches a thread to prevent the GUI from freezing during long network requests.
2. **Data Acquisition:** 
   - Connects to `sec.gov` to download `Series_Class.csv` and `NPORT.zip`.
   - Extracts holdings data (`FUND_REPORTED_HOLDING.tsv`, `IDENTIFIERS.tsv`).
3. **Normalization & Matching:**
   - Cleans input symbols.
   - Matches input symbols to SEC Series IDs using the downloaded Class list.
   - If a direct match fails, it attempts fuzzy matching using Issuer LEI or Normalized Names.
4. **Recursive Traversal (The Lookthrough):**
   - For each fund, it enters the holdings data.
   - It identifies assets that are themselves funds (REITs, Mutual Funds).
   - It recursively descends into those holdings up to the defined `Depth`.
   - It aggregates weights where multiple entries exist for the same ISIN/ID pair to ensure accurate final valuation percentages.
5. **Post-Processing:**
   - Converts internal data structures into the final CSV format.
   - Optionally aggregates results into a flat file.
   - Cleans up temporary downloads and cache files based on user preference.

## 🛠️ Technical Requirements

- **Python 3.x**
- **Dependencies** 
- **Internet Connection:** Required to download NPORT data from the SEC EDGAR website during execution.

### Installation Instructions

1. Ensure you have **Python** and the **pip** package manager installed.
2. Navigate to the project folder containing `Lookthrough.py` and `requirements.txt`.
3. Create a virtual environment (highly recommended for isolation):

   **Using a Virtual Environment (Recommended):**
   
   ```bash
   # Create environment
   python -m venv venv
   
   # Activate the environment
   # On Windows:
   venv\Scripts\activate.bat
   # On Mac/Linux:
   source venv/bin/activate
   
   # Install dependencies from the requirements.txt file
   pip install -r requirements.txt
   ```

   **Direct Installation (if not using a virtual environment):**
   
   If you prefer to install globally, simply run:
   ```bash
   pip install -r requirements.txt
   ```
   *(Note: You must have a `requirements.txt` file in your project root. If generating one manually based on imports, ensure pandas, numpy, requests, and tkinter are included.)*

4. **Run the Tool:**
   Once dependencies are installed, launch the application with:
   
   ```bash
   python Lookthrough.py

## ⚠️ Important Notes

- **Idempotency:** You can run this tool multiple times with different inputs; it does not lock files or retain state between runs (except for user-selected cleanup).
- **Performance:** The first run is slower as it downloads NPORT data. Subsequent runs will be faster if you uncheck "Delete EDGAR files" and reuse the data, but by default, this tool fetches fresh data to ensure accuracy with latest filings.
- **LEI Matching:** The tool uses a "Fuzzy Match" strategy for LEIs (removing special characters) to handle minor formatting discrepancies in SEC data.
