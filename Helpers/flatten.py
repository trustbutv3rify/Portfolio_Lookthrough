import os
import glob
import pandas as pd
from pathlib import Path

### Added function to clean up naming issue
def apply_first_name_by_isin(
    df: pd.DataFrame,
    isin_col: str = "CHILD_ISIN",
    name_col: str = "CHILD_NAME",
    out_col: str = "CANONICAL_NAME",
    sort_cols: list[str] | None = None,
) -> pd.DataFrame:
    out = df.copy()
    isin_clean = out[isin_col].fillna("").astype(str).str.strip().str.upper()
    valid_isin = isin_clean.ne("") & isin_clean.ne("NAN")

    name_clean = (
        out[name_col]
        .fillna("")
        .astype(str)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    non_empty_name = name_clean.ne("")

    work = pd.DataFrame(
        {
            "_ISIN": isin_clean.where(valid_isin),
            "_NAME": name_clean.where(valid_isin & non_empty_name),
        },
        index=out.index,
    )

    isin_to_name = (
        work.dropna(subset=["_ISIN", "_NAME"])
        .drop_duplicates(subset=["_ISIN"], keep="first")
        .set_index("_ISIN")["_NAME"]
        .to_dict()
    )
    mapped = isin_clean.map(isin_to_name)
    out[out_col] = mapped.fillna(name_clean.where(non_empty_name, out[name_col]))
    return out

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
            
        print("Starting CANONICAL Name filter transformation of 'Lookthrough' file...")

        flat_df = apply_first_name_by_isin(
            flat_df,
            isin_col="CHILD_ISIN",
            name_col="CHILD_NAME",
            out_col="CANONICAL_NAME",
            sort_cols=["PARENT_ACCESSION_NUMBER", "DEPTH", "PATH"],
        )
            
        # Save the transformed file (overwrite original)
        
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
            
