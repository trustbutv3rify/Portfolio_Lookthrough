import os
import glob
import pandas as pd
from pathlib import Path

def flatten(output_dir):
    # Convert output_dir to a Path object to support the / operator
    output_path = Path(output_dir)
    
    # Use the Path object to find files (glob works best with strings, so we cast back)
    all_files = glob.glob(str(output_path) + "/*.csv")
    
    # Exclude the flat file itself and the "not found" report.
    symbol_files = [f for f in all_files if "FullPortfolio" not in f and "Symbols_Not_Found" not in f]
    
    if symbol_files:
        # Read and concatenate all valid symbol files.
        dfs = []
        for f in symbol_files:
            dfs.append(pd.read_csv(f, dtype=str))
        flat_df = pd.concat(dfs, ignore_index=True)
        
        # The / operator now works correctly because output_path is a Path object
        save_path = output_path / "FullPortfolio_Lookthough.csv"
        flat_df.to_csv(save_path, index=False)
        print(f"Saved flat table: {save_path.name}")

        # date_str = datetime.now().strftime("%Y%m%d")
        # flat_df.to_csv(output_dir / f"FullPortfolio_Lookthough_{date_str}.csv", index=False)
        # self.logger.info(f"Saved flat table: FullPortfolio_Lookthough_{date_str}.csv")
    else:
        print("No symbol files found to flatten.")

if __name__ == "__main__":
    target_dir = "C:\\Temp\\Output"
    if os.path.isdir(target_dir):
        flatten(target_dir)
    else:
        print(f"Error: {target_dir} is not a valid directory.")
            
