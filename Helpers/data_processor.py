import pandas as pd
from typing import List, Dict, Any
from pathlib import Path

class DataProcessor:
    """
    Handles the logic for processing the NPORT data, recursion, and calculation of weights.
    """
    def __init__(self, logger):
        self.logger = logger

    def sanitize_string(self, val: Any) -> str:
        """Cleans and sanitizes strings: removes extra spaces, handles nulls, uppercases."""
        if pd.isna(val) or val is None:
            return ""
        return str(val).strip().upper()

    def get_initial_mapping(self, series_class_path: Path, symbols: List[str]) -> Dict[str, str]:
        """
        Creates a mapping of Symbol -> Series ID using the Series Class file.
        """
        df = pd.read_csv(series_class_path)
        # Ensure columns exist
        if 'Class Ticker' not in df.columns or 'Series ID' not in df.columns:
            raise ValueError("Series Class file is missing required columns: 'Class Ticker' or 'Series ID'")

        mapping = {}
        for sym in symbols:
            clean_sym = self.sanitize_string(sym)
            # Find the row where Class Ticker matches the symbol
            match = df[df['Class Ticker'].astype(str).str.upper() == clean_sym]
            if not match.empty:
                mapping[clean_sym] = str(match.iloc[0]['Series ID'])
            else:
                self.logger.warning(f"Symbol Not Found: {clean_sym}")
                mapping[clean_sym] = None
        
        return mapping

    def process_lookthrough(
        self, 
        symbols_mapping: Dict[str, str], 
        df_fund_info: pd.DataFrame, 
        df_holdings: pd.DataFrame, 
        recursive_depth: int,
        output_dir: Path
    ) -> List[Path]:
        """
        Main processing loop for recursion and lookthrough.
        """
        output_files = []
        
        # Filter out symbols with no Series ID
        valid_symbols = [sym for sym, sid in symbols_mapping.items() if sid is not None]
        
        for sym in valid_symbols:
            sid = symbols_mapping[sym]
            # Get Accession Number from FUND_REPORTED_INFO
            match = df_fund_info[df_fund_info['SERIES_LEI'] == sid]
            if match.empty:
                continue
            
            acc_num = str(match.iloc[0]['ACCESSION_NUMBER'])
            
            # Start recursion
            results = self._recurse(
                sym, 
                str(match.iloc[0]['SERIES_NAME']), 
                acc_num, 
                recursive_depth, 
                df_holdings, 
                df_fund_info, 
                output_dir
            )
            output_files.extend(results)
            
        return output_files