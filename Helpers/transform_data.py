import pandas as pd
import os
import glob
import logging

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')


def transform_data(directory):
    # 1. Collect all CSV files
    csv_files = glob.glob(os.path.join(directory, "*.csv"))

    # 2. Remove the non-symbol ones
    symbol_files = [f for f in csv_files if "FullPortfolio" not in f and "Symbols_Not_Found" not in f]

    if not csv_files:
        print(f"No CSV files found in {directory}")
        return
    print("Starting transformation of CSV files...")
    for file_path in symbol_files:
        try:
            # Use auto-delimiter and string types to prevent data loss/warnings
            df = pd.read_csv(file_path, dtype=str, sep=None, engine='python')
            # Clean headers
            df.columns = df.columns.str.strip()
            
            # Verify file content
            if 'PARENT_ACCESSION_NUMBER' not in df.columns or 'DEPTH' not in df.columns:
                print(f"Skipping {os.path.basename(file_path)}: Missing required columns (DEPTH or PARENT_ACCESSION_NUMBER).")
                continue
            print(f"Transforming: {os.path.basename(file_path)}")
            # --- Transformation 1: CHILD_ISIN ---
            # Identify all columns that represent a Child ISIN
            isin_cols = [c for c in df.columns if c.startswith("CHILD_") and c.endswith("_ISIN")]
            
            def get_first_isin(row):
                depth = int(row['DEPTH'])
                # The identifier for the current row is CHILD_{DEPTH}_ISIN
                target_col = f"CHILD_{depth}_ISIN"
                if target_col in df.columns:
                    val = str(row[target_col]).strip()
                    if val and val.lower() != 'nan':
                        return val
                return ""
            df['CHILD_ISIN'] = df.apply(get_first_isin, axis=1)

            # --- Transformation 2: ABSOLUTE_WEIGHT ---
            # Option 1: Create WORKING_PERC to handle the /100 calculation correctly
            # This ensures the multiplication chain works as decimal fractions.
            df['WORKING_PERC'] = df['PERCENT_WEIGHT_OF_PARENT'].apply(
                lambda x: float(x) / 100.0 if pd.notna(x) and str(x).strip() != "" else 0.0
            )
            # Build a lookup map for the current file's rows
            # Key: The ISIN of a child, Value: The row's working decimal weight
            # Build a depth-aware lookup map for the current file's rows
            # Key: A tuple of (depth, isin), Value: The row's working decimal weight
            row_weight_map = {}
            for _, row in df.iterrows():
                depth = int(row['DEPTH'])
                isin_col = f"CHILD_{depth}_ISIN"
                if isin_col in df.columns:
                    isin = str(row[isin_col]).strip()
                    if isin and isin.lower() != 'nan':
                        row_weight_map[(depth, isin)] = row['WORKING_PERC']
                        
            def calculate_absolute_weight(row):
                # The path column is "Root_Sym | ISIN_0 | ISIN_1 ... | ISIN_N"
                # Weight of Root = 1.0
                # Weight of row = (Weight of Root) * (Weight of ISIN_0) * ... * (Weight of ISIN_N)

                path_parts = [p.strip() for p in str(row['PATH']).split('|') if p.strip()]
                if not path_parts:
                    return 0.0

                # Index 0 is the Root Symbol (Implicitly 1.0)
                # Indices 1 to N are the Child ISINs
                prod = 1.0
                for i in range(1, len(path_parts)):
                    isin = path_parts[i]
                    # The 'depth' in the CSV is 0-indexed (Depth 0 is the first child).
                    # In the path string, child at index 'i' corresponds to depth 'i-1'.
                    depth_in_csv = i - 1
                    
                    # If the ISIN in the path is the Root itself (recursive child), 
                    # we treat its weight as 1.0 to avoid 'double-dipping' its portfolio weight.
                    if isin == path_parts[0]:
                        prod *= 1.0
                    # --- [LOGIC FIX: UNKNOWN IDENTIFIER HANDLING] ---
                    # If the ISIN is "UNKNOWN", we do not apply a weight from the map (treat as 0.0).
                    # This prevents "UNKNOWN" rows from polluting the calculations of other rows.
                    elif isin == "UNKNOWN":
                        prod *= 0.0
                    else:
                        prod *= row_weight_map.get((depth_in_csv, isin), 0.0)

                return prod
                
            df['ABSOLUTE_WEIGHT'] = df.apply(calculate_absolute_weight, axis=1)
            
            # Drop the temporary helper column (Fixed the Pandas4Warning)
            df = df.drop(columns=['WORKING_PERC'])
            
            # Save the transformed file (overwrite original)
            df.to_csv(file_path, index=False, sep=',')
            
        except Exception as e:
            print(f"Error processing {os.path.basename(file_path)}: {e}")
            
    print("Transformation complete.")

if __name__ == "__main__":
    target_dir = "C:\\Temp\\Output"
    if os.path.isdir(target_dir):
                transform_data(target_dir)
    else:
        print(f"Error: {target_dir} is not a valid directory.")

    #if len(sys.argv) < 2:
    #    print("Usage: python transform_lookthrough.py <directory_path>")
    #else:
    #    target_dir = sys.argv[1]
    #    if os.path.isdir(target_dir):
    #        transform_data(target_dir)
    #    else:
    #        print(f"Error: {target_dir} is not a valid directory.")