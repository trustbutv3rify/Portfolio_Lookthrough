###############################################################################
###                                                                         ###
### Typical Use:  Main program entry point for the Fund Lookthrough Tool.   ###
###                                                                         ###
###               GUI is called, user provides input CSV and output is      ###
###               a lookthrough of funds to individual stocks per symbol    ###
###               with option to append all symbols into a single flat      ###
###               table.                                                    ###
###                                                                         ###
###                                      trustbutv3ify - 2026/12/24         ###
###############################################################################

import os
import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox
from datetime import datetime
from pathlib import Path
import logging
import threading
import re
import glob

from Helpers.file_manager import FileManager
from Helpers.data_downloader import SECDownloader
from Helpers.transform_data import transform_data
from Helpers.flatten import flatten

def clean_id(val):
    """Normalize IDs by stripping whitespace and removing .0 from numeric strings."""
    if pd.isna(val):
        return ""
    s = str(val).strip()
    if s.endswith('.0'):
        s = s[:-2]
    return s

def clean_lei(val):
    """Remove all non-alphanumeric characters from an LEI string for fuzzy matching."""
    if pd.isna(val):
        return ""
    return re.sub(r'[^A-Z0-9]', '', str(val).strip().upper())

def normalize_text(text: str) -> str:
    """Normalize strings by stripping non-alphanumeric characters and collapsing whitespace."""
    if pd.isna(text) or text == "":
        return ""
    s = str(text).upper()
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

class LookthroughApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Fund Lookthrough Tool")
        self.root.geometry("600x450")
        
        self.input_file = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.delete_edgar = tk.BooleanVar(value=False)
        self.cleanup_temp = tk.BooleanVar(value=False)
        self.cleanup_logs = tk.BooleanVar(value=False)
        self.recursive_depth = tk.IntVar(value=3)
        self.append_flat = tk.BooleanVar(value=True)
        
        self.setup_ui()

        # FIX: Prevent propagation to the root logger to stop double-printing
        self.date_str = datetime.now().strftime("%Y%m%d%H%M%S")
        self.logger = logging.getLogger("Lookthrough")
        self.logger.propagate = False 
        self.logger.setLevel(logging.DEBUG)

        if not self.logger.handlers:
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(logging.Formatter('%(message)s'))
            self.logger.addHandler(console_handler)
            
            # 2. File Handler Logic
            # Use the current working directory as base.
            logs_dir = os.path.join(os.getcwd(), "Logs") # Fallback to root
            
            # Create the Logs directory if it doesn't exist
            os.makedirs(logs_dir, exist_ok=True)
            
            file_handler = logging.FileHandler(os.path.join(logs_dir, f"Log_{self.date_str}.txt"))
            file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
            self.logger.addHandler(file_handler)
            
        self.logger.info("Application started.")

    def setup_ui(self):
        padding = {'padx': 10, 'pady': 5}
        tk.Label(self.root, text="Input CSV File:").grid(row=0, column=0, sticky='w', **padding)
        tk.Entry(self.root, textvariable=self.input_file, width=50).grid(row=0, column=1, **padding)
        tk.Button(self.root, text="Browse", command=self.browse_input).grid(row=0, column=2, **padding)

        tk.Label(self.root, text="Output Directory:").grid(row=1, column=0, sticky='w', **padding)
        tk.Entry(self.root, textvariable=self.output_dir, width=50).grid(row=1, column=1, **padding)
        tk.Button(self.root, text="Browse", command=self.browse_output).grid(row=1, column=2, **padding)

        tk.Checkbutton(self.root, text="Delete EDGAR files", variable=self.delete_edgar).grid(row=2, column=0, columnspan=2, sticky='w', **padding)
        tk.Checkbutton(self.root, text="Cleanup intermediate files", variable=self.cleanup_temp).grid(row=3, column=0, columnspan=2, sticky='w', **padding)
        tk.Checkbutton(self.root, text="Delete Logs", variable=self.cleanup_logs).grid(row=4, column=0, columnspan=2, sticky='w', **padding) 
        tk.Checkbutton(self.root, text="Append to single flat table", variable=self.append_flat).grid(row=5, column=0, columnspan=2, sticky='w', **padding)

        tk.Label(self.root, text="Recursive Depth:").grid(row=6, column=0, sticky='w', **padding)
        tk.Entry(self.root, textvariable=self.recursive_depth).grid(row=6, column=1, sticky='w', **padding)

        self.run_btn = tk.Button(self.root, text="Run Lookthrough", command=self.start_thread, bg="green", fg="white", height=2, width=20)
        self.run_btn.grid(row=7, column=0, columnspan=3, pady=20)

    def browse_input(self):
        path = filedialog.askopenfile(filetypes=[("CSV files", "*.csv")])
        if path: self.input_file.set(path.name)

    def browse_output(self):
        path = filedialog.askdirectory()
        if path: self.output_dir.set(path)

    def start_thread(self):
        thread = threading.Thread(target=self.run_process)
        thread.daemon = True
        thread.start()

    def run_process(self):
        self.run_btn.config(state='disabled')
        try:
            input_path = self.input_file.get()
            output_dir_str = self.output_dir.get()
            
            if not input_path or not output_dir_str:
                messagebox.showerror("Error", "Please select both input file and output directory.")
                return
            self.logger.info(f"Starting process for {input_path}")
            
            output_dir = FileManager.ensure_dir(output_dir_str)
            logs_dir = os.path.join(os.getcwd(), "Logs")
            temp_base = FileManager.ensure_dir(os.path.join(output_dir_str, "temp_processing"))
            
            downloader = SECDownloader(Path(temp_base))
            series_class_path = downloader.download_series_class()
            nport_zip_path = downloader.download_nport_zip()
            extracted_path = downloader.extract_nport_zip(nport_zip_path)
            self.logger.info("Loading NPORT data into memory...")
            df_fund_info = pd.read_csv(f"{extracted_path}/FUND_REPORTED_INFO.tsv", sep='\t', low_memory=False, skipinitialspace=True)
            df_holdings = pd.read_csv(f"{extracted_path}/FUND_REPORTED_HOLDING.tsv", sep='\t', low_memory=False, skipinitialspace=True)
            self.logger.info("Loading IDENTIFIERS table...")
            df_identifiers = pd.read_csv(f"{extracted_path}/IDENTIFIERS.tsv", sep='\t', usecols=['HOLDING_ID', 'IDENTIFIER_ISIN'], low_memory=False, skipinitialspace=True)
            
            df_identifiers['HOLDING_ID'] = df_identifiers['HOLDING_ID'].apply(clean_id)
            df_ids_clean = df_identifiers[
                df_identifiers['IDENTIFIER_ISIN'].notna() & 
                (df_identifiers['IDENTIFIER_ISIN'].astype(str).str.strip() != "")
            ].copy()
            
            df_ids_clean = df_ids_clean.drop_duplicates(subset=['HOLDING_ID'], keep='first')
            identifier_map = dict(zip(df_ids_clean['HOLDING_ID'], df_ids_clean['IDENTIFIER_ISIN']))
            
            del df_identifiers
            
            input_df = pd.read_csv(input_path, index_col=False)
            if 'Symbol' not in input_df.columns:
                raise ValueError("Input CSV must contain a 'Symbol' column.")

            # 1. Manual overrides for funds whose SEC Class Ticker field is blank
            MANUAL_SERIES_MAP = {
                "SGDLX": "S000067147",  # Sprott Gold Equity Fund (Investor Class)
                "SGDIX": "S000067147",  # Sprott Gold Equity Fund (Institutional Class)
            }

            # 2. Money market funds (Form N-MFP filers, exempt from N-PORT) & brokerage cash rows
            CASH_EQUIVALENT_SYMBOLS = {
                "SPAXX",
                "FDRXX",
                "FZFXX",
                "VMFXX",
                "SWVXX",
                "PENDING ACTIVITY",
            }
            
            symbols = input_df['Symbol'].dropna().unique().tolist()
            series_class_df = pd.read_csv(series_class_path)
            series_class_df["clean_ticker"] = (
                series_class_df["Class Ticker"].fillna("").astype(str).apply(normalize_text)
            )
            
            mapping = {}
            not_found = []
            cash_symbols = []
            for sym in symbols:
                clean_sym = normalize_text(sym)

                if clean_sym in CASH_EQUIVALENT_SYMBOLS:
                    cash_symbols.append(clean_sym)
                    continue

                if clean_sym in MANUAL_SERIES_MAP:
                    mapping[clean_sym] = MANUAL_SERIES_MAP[clean_sym]
                    continue

                match = series_class_df[series_class_df["clean_ticker"] == clean_sym]

                if not match.empty:
                    mapping[clean_sym] = str(match.iloc[0]["Series ID"]).strip()
                else:
                    not_found.append(str(sym))
            
            if not_found:
                pd.DataFrame(not_found, columns=['Symbol']).to_csv(output_dir / "Symbols_Not_Found.csv", index=False)
                self.logger.warning(f"Symbols not found: {not_found}")
            
            df_fund_info['SERIES_ID'] = df_fund_info['SERIES_ID'].apply(clean_id)
            df_fund_info['SERIES_LEI'] = df_fund_info['SERIES_LEI'].apply(clean_id)
            df_fund_info['NORM_NAME'] = df_fund_info['SERIES_NAME'].apply(normalize_text)
            
            # PRE-CALCULATE DATABASE NORMALIZATIONS
            df_holdings['CLEAN_LEI'] = df_holdings['ISSUER_LEI'].apply(clean_lei)
            # OPTIMIZATION: Use vectorized pandas to build lookups
            primary_lei_lookup = df_fund_info.set_index('SERIES_LEI')['ACCESSION_NUMBER'].to_dict()
            
            fuzzy_lei_lookup = {}
            df_fuzzy = df_fund_info.dropna(subset=['SERIES_LEI']).copy()
            df_fuzzy['CLEAN_LEI_FOR_FUZZY'] = df_fuzzy['SERIES_LEI'].apply(clean_lei)
            fuzzy_lei_lookup = df_fuzzy.drop_duplicates('CLEAN_LEI_FOR_FUZZY').set_index('CLEAN_LEI_FOR_FUZZY')['ACCESSION_NUMBER'].to_dict()
            # GLOBAL LEI SCAN MAP (Vectorized Fix)
            global_lei_to_acc = df_holdings.dropna(subset=['CLEAN_LEI']).drop_duplicates('CLEAN_LEI').set_index('CLEAN_LEI')['ACCESSION_NUMBER'].to_dict()
            # NORMALIZED NAME MAP (Vectorized Fix)
            name_to_acc = df_fund_info.dropna(subset=['NORM_NAME']).drop_duplicates('NORM_NAME').set_index('NORM_NAME')['ACCESSION_NUMBER'].to_dict()
            entry_point_lookup = df_fund_info.set_index('SERIES_ID')['ACCESSION_NUMBER'].to_dict()
            series_id_to_name = df_fund_info.set_index('SERIES_ID')['SERIES_NAME'].to_dict()
            
            # OPTIMIZATION: Dictionary of Tuples (Extreme Performance Fix)
            # Added 'ACCESSION_NUMBER' back so the groupby can actually function.
            required_cols = ['HOLDING_ID', 'ISSUER_TITLE', 'ISSUER_TYPE', 'ASSET_CAT', 'ISSUER_LEI', 'PERCENTAGE', 'ACCESSION_NUMBER']
            holdings_subset = df_holdings[required_cols].copy()
            
            holdings_map = {}
            # Iterate over the groupby object - very fast in Python
            grouped = holdings_subset.groupby('ACCESSION_NUMBER')
            for acc, group in grouped:
                # Store as a list of tuples (faster than list of dicts)
                holdings_map[acc] = list(group.itertuples(index=False, name=None))
            
            all_results_for_flat = []
            
            for sym, sid in mapping.items():
                acc_num = entry_point_lookup.get(sid)
                if not acc_num:
                    self.logger.warning(f"Could not find Accession Number for Symbol {sym} (Series ID: {sid})")
                    continue
                
                parent_name = series_id_to_name.get(sid, "Unknown Name")
                
                symbol_records = []
                # Removed accum_weight from stack
                stack = [[sym, parent_name, acc_num, 0, [sym], {sym}]]
                
                while stack:
                    curr = stack.pop()
                    p_sym, p_name, p_acc, depth, path_list, ancestry_set = curr
                    
                    holdings_data = holdings_map.get(p_acc, [])
                    
                    temp_holdings_raw = []
                    for row_tuple in holdings_data:
                        h_id, h_title, h_type, h_cat, h_lei, h_pct, _ = row_tuple
                        
                        h_id_clean = clean_id(h_id)
                        child_isin = identifier_map.get(h_id_clean, "UNKNOWN")
                        
                        if child_isin in ancestry_set or child_isin == p_sym:
                            continue
                        
                        child_lei_clean = clean_id(h_lei)
                        
                        # Reverted to raw percentage from NPORT data
                        final_weight = float(h_pct) if pd.notna(h_pct) else 0.0
                        
                        temp_holdings_raw.append({
                            "ISIN": child_isin,
                            "HOLDING_ID": h_id_clean,
                            "NAME": h_title,
                            "TYPE": h_type,
                            "CAT": h_cat,
                            "LEI": child_lei_clean,
                            "WEIGHT": final_weight
                        })
                    
                    if temp_holdings_raw:
                        grouped_results = {}
                        for item in temp_holdings_raw:
                            key = (item['ISIN'], item['HOLDING_ID'])
                            if key not in grouped_results:
                                grouped_results[key] = {
                                    "ISIN": item['ISIN'],
                                    "HOLDING_ID": item['HOLDING_ID'],
                                    "NAME": item['NAME'],
                                    "TYPE": item['TYPE'],
                                    "CAT": item['CAT'],
                                    "LEI": item['LEI'],
                                    "WEIGHT": 0.0
                                }
                            grouped_results[key]["WEIGHT"] += item['WEIGHT']
                        
                        for key, data in grouped_results.items():
                            child_isin = data['ISIN']
                            child_name = data['NAME']
                            child_type = data['TYPE']
                            child_cat = data['CAT']
                            child_lei = data['LEI']
                            final_weight = data['WEIGHT']
                            
                            new_path_list = path_list + [child_isin]
                            path_str = " | ".join(new_path_list)
                            
                            record = {
                                "PARENT_SYMBOL": p_sym,
                                "PARENT_SERIES_NAME": p_name,
                                "PARENT_ACCESSION_NUMBER": p_acc,
                                f"CHILD_{depth}_ISIN": child_isin if depth < 6 else "",
                                "CHILD_NAME": child_name,
                                "ASSET_CAT": child_cat,
                                "ISSUER_TYPE": child_type,
                                "DEPTH": depth,
                                "PATH": path_str,
                                "PERCENT_WEIGHT_OF_PARENT": final_weight
                            }
                            symbol_records.append(record)
                            all_results_for_flat.append(record)
                            
                            if child_type == 'RF' and child_cat != 'STIV' and child_cat != 'OTHER' and depth < self.recursive_depth.get():
                                child_acc = None
                                
                                child_acc = primary_lei_lookup.get(child_lei)
                                if not child_acc:
                                    child_acc = fuzzy_lei_lookup.get(clean_lei(child_lei))
                                if not child_acc:
                                    child_acc = global_lei_to_acc.get(clean_lei(child_lei))
                                if not child_acc:
                                    child_acc = name_to_acc.get(normalize_text(child_name))
                                
                                if child_acc:
                                    new_ancestry = ancestry_set.copy()
                                    new_ancestry.add(child_isin)
                                    stack.append([p_sym, p_name, child_acc, depth + 1, new_path_list, new_ancestry])
                                else:
                                    self.logger.debug(f"REC_FAIL: {child_name} at depth {depth} | LEI: {child_lei} | ISIN: {child_isin} | No match in any lookup")
                            else:
                                continue
                
                if symbol_records:
                    pd.DataFrame(symbol_records).to_csv(output_dir / f"{sym}.csv", index=False)
                    self.logger.info(f"Saved {sym}.csv with {len(symbol_records)} records.")

            # Run the transformation on the directory.
            # This will update all individual symbol files correctly.
            transform_data(output_dir)

            if self.append_flat.get():
                flatten(output_dir)
            
            if self.cleanup_temp.get():
                FileManager.cleanup_dir(str(temp_base))
            if self.delete_edgar.get():
                FileManager.cleanup_dir(str(downloader.sec_edgar_dir))
            if self.cleanup_logs.get():
                try:
                    # Use the same logs_dir variable defined above
                    target_log_file = os.path.join(logs_dir, f"Log_{self.date_str}.txt")
                    
                    # Check if the file actually exists before deleting (safety check)
                    if os.path.exists(target_log_file):
                        os.remove(target_log_file)
                        self.logger.info(f"Deleted log: {target_log_file}")
                    else:
                        self.logger.debug(f"Target log not found at {target_log_file}, skipping deletion.")
                        
                except Exception as cleanup_err:
                    self.logger.warning(f"Error clearing logs: {str(cleanup_err)}")
                
            self.logger.info("Process complete.")

            messagebox.showinfo("Success", "Lookthrough processing complete.")
        except Exception as e:
            self.logger.error(f"Error occurred: {str(e)}")
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
        finally:
            self.run_btn.config(state='normal')

if __name__ == "__main__":
    root = tk.Tk()
    app = LookthroughApp(root)
    root.mainloop()