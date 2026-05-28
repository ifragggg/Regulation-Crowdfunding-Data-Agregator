import requests
import pandas as pd
import time
from datetime import datetime

def build_reg_cf_dataset(start_year, end_year, user_agent):
    """
    Scrapes SEC EDGAR master index files to aggregate Reg CF filing data.
    """
    headers = {'User-Agent': user_agent}
    base_url = "https://www.sec.gov/Archives/edgar/full-index/{}/QTR{}/master.idx"
    
    all_filings = []

    # 1. Fetch and Parse Quarterly Index Files
    for year in range(start_year, end_year + 1):
        for qtr in range(1, 5):
            # Prevent future quarter requests in the current year
            if year == datetime.now().year and qtr > (datetime.now().month - 1) // 3 + 1:
                break
                
            url = base_url.format(year, qtr)
            response = requests.get(url, headers=headers)
            
            if response.status_code != 200:
                print(f"Failed to fetch {year} Q{qtr} index. Status Code: {response.status_code}")
                continue

            # The master.idx file has a header block. Data starts after the horizontal dashed line.
            content = response.text
            try:
                data_lines = content.split("--------------------------------------------------------")[1].strip()
            except IndexError:
                continue

            # Index line format: CIK|Company Name|Form Type|Date Filed|Filename
            for line in data_lines.split('\n'):
                parts = line.split('|')
                if len(parts) == 5:
                    form_type = parts[2].strip()
                    # Capture original offerings, annual reports, and termination notices
                    if form_type in ['C', 'C-AR', 'C-TR']:
                        all_filings.append({
                            'CIK': parts[0].strip(),
                            'Company Name': parts[1].strip(),
                            'Form Type': form_type,
                            'Date Filed': parts[3].strip()
                        })

            # Respect SEC rate limits (maximum 10 requests per second)
            time.sleep(0.15)

    df = pd.DataFrame(all_filings)
    if df.empty:
        print("No Reg CF filings found.")
        return pd.DataFrame()

    # 2. Filter and Aggregate Data per CIK
    # Isolate companies that have filed at least one base Form C
    c_filers = df[df['Form Type'] == 'C']['CIK'].unique()
    df_cf = df[df['CIK'].isin(c_filers)]

    aggregated_data = []

    for cik, group in df_cf.groupby('CIK'):
        company_name = group['Company Name'].iloc[0]
        
        # Sort values by date to ensure historical accuracy
        group = group.sort_values(by='Date Filed')
        
        # Isolate C-ARs
        c_ar_filings = group[group['Form Type'] == 'C-AR']['Date Filed'].tolist()
        num_c_ar = len(c_ar_filings)
        
        # Isolate C-TRs
        c_tr_filings = group[group['Form Type'] == 'C-TR']['Date Filed'].tolist()
        c_tr_filed = len(c_tr_filings) > 0
        c_tr_date = c_tr_filings[0] if c_tr_filed else None

        aggregated_data.append({
            'CIK': cik,
            'Company Name': company_name,
            'Number of C-AR Filings': num_c_ar,
            'C-AR Filing Dates': ", ".join(c_ar_filings),
            'C-TR Filed': c_tr_filed,
            'C-TR Date': c_tr_date
        })

    result_df = pd.DataFrame(aggregated_data)
    return result_df

if __name__ == "__main__":
    # UPDATE THIS HEADER TO AVOID BEING BLOCKED BY THE SEC
    USER_AGENT = "Columbia University db3818@columbia.edu"
    
    # Reg CF started in May 2016. Set end_year to the current year.
    START_YEAR = 2016
    END_YEAR = datetime.now().year
    
    print(f"Starting EDGAR scrape from {START_YEAR} to {END_YEAR}...")
    final_dataset = build_reg_cf_dataset(START_YEAR, END_YEAR, USER_AGENT)
    
    if not final_dataset.empty:
        output_filename = "reg_cf_compliance_data.csv"
        final_dataset.to_csv(output_filename, index=False)
        print(f"Data aggregation complete. Output saved to {output_filename}.")
        print(final_dataset.head())