"""CivicPulse monthly data pipeline entry point."""
from load_data import load_all_files

def main() -> None:
    print("CivicPulse 12-month data pipeline started.")
    load_all_files()
    print("Pipeline completed. Run python verify_data.py to verify results.")

if __name__ == "__main__":
    main()
