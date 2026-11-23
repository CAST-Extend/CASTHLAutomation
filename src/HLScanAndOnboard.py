import os
import validators
import subprocess
import threading
import logging
import csv
from datetime import datetime
import math
file_lock = threading.Lock()
consolidated_lock = threading.Lock()
# Mapping dictionary for return codes and their corresponding messages
return_code_messages = {
    0: "Error Code-0 : Ok",
    1: "Error Code-1 : Command Line general failure",
    2: "Error Code-2 : Command Line options parse error",
    3: "Error Code-3 : Command Line techno discovery error",
    4: "Error Code-4 : Command Line analysis error",
    5: "Error Code-5 : Command Line result upload error",
    6: "Error Code-6 : Command Line source dir or output dir validation error",
    7: "Error Code-7 : Command Line result saving to zip file error",
    8: "Error Code-8 : Command Line upload from zip file error",
    9: "Error Code-9 : Command Line unziping jars or zip error"
}

def read_properties_file(filename):
    properties = {}
    print(f"Reading properties from file: {filename}")
    with open(filename, 'r') as file:
        for line in file:
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('['):  # Skip empty lines and comments
                key, value = line.split('=', 1)
                properties[key.strip()] = value.strip()
    return properties

def validate_config(properties):
    required_params = ['highlight_perl_dir', 'highlight_analyzer_dir', 'src_dir_analyze', 'IGNORED_DIR', 'IGNORED_PATHS', 'IGNORED_FILES',
                       'highlight_base_url', 'highlight_executable', 'logs_dir', 'highlight_company_id', 'highlight_token', 'config_dir', 'RESULTS',
                       'highlight_application_mapping', 'MAX_BATCHES', 'Keyword_Scan']
    for key, value in properties.items():
        if key =='highlight_perl_dir' and not os.path.exists(value):
            print(f"Program stopped bacause {key} Folder -> {value} does not exists!")
            raise ValueError(f"Program stopped bacause {key} Folder -> {value} does not exists!")
        
        if key =='highlight_analyzer_dir' and not os.path.exists(value):
            print(f"Program stopped bacause {key} Folder -> {value} does not exists.")
            raise ValueError(f"Program stopped bacause {key} Folder -> {value} does not exists.")
        
        if key =='src_dir_analyze' and not os.path.exists(value):
            print(f"Program stopped bacause {key} Folder -> {value} does not exists.")
            raise ValueError(f"Program stopped bacause {key} Folder -> {value} does not exists.")
        
        if key =='highlight_executable' and not os.path.isfile(value):
            print(f"Program stopped bacause {key} File -> {value} does not exists.")
            raise ValueError(f"Program stopped bacause {key} File -> {value} does not exists.")
        
        if key =='logs_dir' and not os.path.exists(value):
            print(f"Program stopped bacause {key} Folder -> {value} does not exists.")
            raise ValueError(f"Program stopped bacause {key} Folder -> {value} does not exists.")
        
        if key =='config_dir' and not os.path.exists(value):
            print(f"Program stopped bacause {key} Folder -> {value} does not exists.")
            raise ValueError(f"Program stopped bacause {key} Folder -> {value} does not exists.")
        
        if key =='RESULTS' and not os.path.exists(value):
            print(f"Program stopped bacause {key} Folder -> {value} does not exists.")
            raise ValueError(f"Program stopped bacause {key} Folder -> {value} does not exists.")
        
        if key =='highlight_application_mapping' and not os.path.isfile(value):
            print((f"Program stopped bacause {key} File -> {value} does not exists."))
            raise ValueError(f"Program stopped bacause {key} File -> {value} does not exists.")
        
        if key =='highlight_base_url':
            if not value.endswith(".com") or not validators.url(value):
                print(f"Program stopped bacause The URL '{value}' is not valid.")
                raise ValueError(f"Program stopped bacause The URL '{value}' is not valid.")
            
        if key =='Keyword_Scan' and not os.path.isfile(value):
            print((f"Program stopped bacause {key} File -> {value} does not exists."))
            raise ValueError(f"Program stopped bacause {key} File -> {value} does not exists.")
        
    missing_params = [param for param in required_params if param not in properties]
    if missing_params:
        print(f"Program stopped bacause required parameters not in the config.properties: {', '.join(missing_params)}")
        raise ValueError(f"Program stopped bacause required parameters not in the config.properties: {', '.join(missing_params)}")

def check_duplicate_app_ids(applications):
    seen_ids = set()
    duplicates = []

    for item in applications:
        app_id = item[1]
        if app_id in seen_ids:
            duplicates.append(app_id)
        else:
            seen_ids.add(app_id)

    return duplicates

def create_fixed_batches(applications, num_batches):
    batch_size = len(applications) // num_batches
    remaining_apps = len(applications) % num_batches
    batches = []
    start = 0
    
    for i in range(num_batches):
        batch_end = start + batch_size + (1 if i < remaining_apps else 0)
        batches.append(applications[start:batch_end])
        start = batch_end
    
    return batches

def parse_timestamp(timestamp_str):
    return datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S,%f")

def calculate_execution_time(log_file_path):
    try:
        with open(log_file_path, 'r', encoding="utf-8") as file:
            lines = file.readlines()
            
            start_time = parse_timestamp(lines[0][:23])  # Extracting timestamp from the first line
            
            end_time = parse_timestamp(lines[-1][:23])  # Extracting timestamp from the last line
            
            execution_time = end_time - start_time
            
            return str(start_time)[:-4], str(end_time)[:-4], round((execution_time.total_seconds() / 60) ,2)  # Convert to minutes
    except Exception as e:
        print(f"Error reading log file {log_file_path}: {str(e)}")
        logging.error(f"Error reading log file {log_file_path}: {str(e)}")
        return None
def update_application_status(application_file, app_id, status):
    with file_lock:
        with open(application_file, 'r', newline='') as file:
            rows = list(csv.reader(file, delimiter=';'))

        if not rows:
            return

        # Make sure header has Status column
        if len(rows[0]) < 3:
            rows[0].append('Status')

        for row in rows[1:]:
            if len(row) >= 2 and row[1].strip() == app_id:
                if len(row) >= 3:
                    row[2] = status
                else:
                    row.append(status)
                break

        with open(application_file, 'w', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerows(rows)
def process_application(app_name, app_id, log_file, output_txt_file, output_csv_file, SOURCES, HIGHLIGHT_EXE, ANALYZER_DIR, PERL, URL, TOKEN, COMPANY_ID, IGNORED_DIR, IGNORED_PATHS, IGNORED_FILES, RESULTS, Keyword_Scan,APPLICATIONS_FILE_PATH,consolidated_csv_file,consolidated_txt_file,machine):
    try:
        update_application_status(
            APPLICATIONS_FILE_PATH,
            app_id,
            "In Progress"
        )

        if os.path.exists(log_file):
            os.remove(log_file)

        source_path = os.path.join(SOURCES, f'{app_name}')
        def check_files(source_path):
            for file in os.listdir(source_path):
                return True
            return False

        if os.path.exists(source_path) and check_files(source_path):
            print("sourcecode present")
            logging.info(f'Analysing Application: {app_name} ......')
            print(f'Analysing Application: {app_name} .....')
            completed_process = subprocess.run([
                'java', '-jar', HIGHLIGHT_EXE,
                '--workingDir=' + os.path.join(RESULTS, f'{app_name}'),
                '--sourceDir=' + source_path,
                '--analyzerDir=' + ANALYZER_DIR,
                '--perlInstallDir=' + PERL,
                '--serverUrl=' + URL,
                '--tokenAuth=' + TOKEN,
                '--applicationId=' + app_id,
                '--companyId=' + COMPANY_ID,
                '--keywordScan=' + Keyword_Scan,
                '--ignoreDirectories=' + IGNORED_DIR,
                '--ignorePaths=' + IGNORED_PATHS,
                '--ignoreFiles=' + IGNORED_FILES
            ], check=True, capture_output=True, text=True)
            print("Return code check:",completed_process.returncode)
            if completed_process.returncode == 0:
                status = "Passed"
                reason = "Application processed successfully"
                logging.info(f'Analysed Application: {app_name}.\n')
                print(f'Analysed Application: {app_name}.\n')
                start_time, end_time, execution_time = calculate_execution_time(log_file)
                update_application_status(
                    APPLICATIONS_FILE_PATH,
                    app_id,
                    "Completed"
                )
            else:
                status = "Failed"
                reason = return_code_messages.get(completed_process.returncode, f"Unknown return code: {completed_process.returncode}")
                logging.error(f'Analysis for the Application: {app_name} is failed with the reason -> {reason}.\n')
                print(f'Analysis for the Application: {app_name} is failed with the reason -> {reason}.\n')
                start_time, end_time, execution_time = calculate_execution_time(log_file)

                update_application_status(
                    APPLICATIONS_FILE_PATH,
                    app_id,
                    "Error"
                )
            # logging.info(f'Return code: {completed_process.returncode}')
        else:
            status = "Failed"
            reason = "Source code not present"
            logging.error(f'Analysis for the Application: {app_name} is failed because source code not present.\n')
            print(f'Analysis for the Application: {app_name} is failed because source code not present.\n')
            start_time, end_time, execution_time = 'N/A', 'N/A', 'N/A'
            update_application_status(
                APPLICATIONS_FILE_PATH,
                app_id,
                "Source code not present"
            )

    except subprocess.CalledProcessError as e:
        status = "Failed"
        reason = return_code_messages.get(e.returncode, f"Unknown return code: {e.returncode}")
        logging.error(f'Error processing application: {app_name} - {reason}.\n')
        print(f'Error processing application: {app_name} - {reason}.\n')
        # logging.error('Application processing failed.')
        start_time, end_time, execution_time = calculate_execution_time(log_file)
        update_application_status(
            APPLICATIONS_FILE_PATH,
            app_id,
            "Error"
        )
    with consolidated_lock:
        with open(consolidated_csv_file, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile, lineterminator='\n')
            writer.writerow([
                app_name,
                status,
                reason,
                log_file,
                start_time,
                end_time,
                execution_time,
                machine
            ])

    # Write output data to txt
    with consolidated_lock:
        with open(consolidated_txt_file, 'a', newline='', encoding='utf-8') as txtfile:
            writer = csv.writer(txtfile, lineterminator='\n')
            writer.writerow([
                app_name,
                status,
                reason,
                log_file,
                start_time,
                end_time,
                execution_time,
                machine
            ])

    # Write output data to CSV
    with open(output_csv_file, 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow([app_name, status, reason, log_file, start_time, end_time, execution_time])

    # Write output data to txt
    with open(output_txt_file, 'a', newline='') as txtfile:
        writer = csv.writer(txtfile)
        writer.writerow([app_name, status, reason, log_file, start_time, end_time, execution_time])
def remove_empty_rows(file_path):
    with open(file_path, 'r', newline='', encoding='utf-8') as file:
        rows = list(csv.reader(file))

    # Keep only rows that contain at least one non-empty value
    rows = [
        row for row in rows
        if any(cell.strip() for cell in row)
    ]

    with open(file_path, 'w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerows(rows)
def process_batch(batch, thread_id, output_txt_file, output_csv_file, RESULTS, SOURCES, HIGHLIGHT_EXE, ANALYZER_DIR, PERL, URL, TOKEN, COMPANY_ID, IGNORED_DIR, IGNORED_PATHS, IGNORED_FILES, Keyword_Scan,APPLICATIONS_FILE_PATH,consolidated_csv_file,consolidated_txt_file,machine):
    thread_log_file = f"thread_{thread_id}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.log"
    logging.basicConfig(filename=thread_log_file, level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logging.info(f'Thread {thread_id} started.')
    start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logging.info(f'Thread {thread_id} start time: {start_time}')
    logging.info(f'Thread {thread_id} processing applications: {batch}')

    for app_name, app_id in batch:
        #log_file = os.path.join(LOG_FOLDER, f'HLAutomation_{app_name}.log')
        log_file = os.path.join(RESULTS, rf'{app_name}\HLAutomation.log')
        process_application(app_name, app_id, log_file, output_txt_file, output_csv_file, SOURCES, HIGHLIGHT_EXE, ANALYZER_DIR, PERL, URL, TOKEN, COMPANY_ID, IGNORED_DIR, IGNORED_PATHS, IGNORED_FILES, RESULTS, Keyword_Scan,APPLICATIONS_FILE_PATH,consolidated_csv_file,consolidated_txt_file,machine)

    end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logging.info(f'Thread {thread_id} end time: {end_time}')
    logging.info(f'Thread {thread_id} finished.')

def main(APPLICATIONS_FILE_PATH):
    try:
        from pathlib import Path

        filename = Path(APPLICATIONS_FILE_PATH)
        filename = filename.stem

        # Get machine name

        # Read properties from the config file
        properties = read_properties_file(r'Config/config.properties')

        # Extract properties
        PERL = properties.get('highlight_perl_dir')
        ANALYZER_DIR = properties.get('highlight_analyzer_dir')
        SOURCES = properties.get('src_dir_analyze')
        IGNORED_DIR = properties.get('IGNORED_DIR')
        IGNORED_PATHS = properties.get('IGNORED_PATHS')
        IGNORED_FILES = properties.get('IGNORED_FILES')
        URL = properties.get('highlight_base_url')
        HIGHLIGHT_EXE = properties.get('highlight_executable')
        LOG_FOLDER = properties.get('logs_dir')
        COMPANY_ID = properties.get('highlight_company_id')
        TOKEN = properties.get('highlight_token')
        CONFIG = properties.get('config_dir')
        RESULTS = properties.get('RESULTS')
        Keyword_Scan = properties.get('Keyword_Scan')
        APPLICATIONS_FILE_PATH = APPLICATIONS_FILE_PATH
        MAX_BATCHES = int(properties.get('MAX_BATCHES'))

        datetime_now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        # Set up logging
        log_file = os.path.join(
            LOG_FOLDER,
            f"script_log_{filename}_{datetime_now}.log"
        )

        logging.basicConfig(
            filename=log_file,
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )

        # Validate config properties
        validate_config(properties)

        # Check if the APPLICATIONS_FILE_PATH is specified
        if APPLICATIONS_FILE_PATH is None:
            print(
                "Program stopped Because 'APPLICATIONS_FILE_PATH' "
                "is not specified in config.properties"
            )

            raise ValueError(
                "Program stopped Because 'APPLICATIONS_FILE_PATH' "
                "is not specified in config.properties"
            )

        # Check if the LOG_FOLDER is specified
        if LOG_FOLDER is None:
            logging.error(
                "Program stopped Because 'LOG_FOLDER' "
                "is not specified in config.properties"
            )

            raise ValueError(
                "Program stopped Because 'LOG_FOLDER' "
                "is not specified in config.properties"
            )

        logging.info('------------------------------------------------')
        logging.info(
            f'APPLICATIONS CONFIG PATH: {APPLICATIONS_FILE_PATH}'
        )
        logging.info('------------------------------------------------')

        # ============================================================
        # CONSOLIDATED CSV FILE
        # ============================================================

        consolidated_csv_file = os.path.join(
            LOG_FOLDER,
            'consolidated_summary.csv'
        )

        file_exists = os.path.exists(consolidated_csv_file)

        with open(
            consolidated_csv_file,
            'a',
            newline='',
            encoding='utf-8'
        ) as csvfile:

            writer = csv.writer(
                csvfile,
                lineterminator='\n'
            )

            if (
                not file_exists
                or os.path.getsize(consolidated_csv_file) == 0
            ):
                writer.writerow([
                    'Application Name',
                    'Status',
                    'Reason',
                    'Log File Path',
                    'Start Time',
                    'End Time',
                    'Total Time in Minutes',
                    'Node/Machine'
                ])

        # ============================================================
        # CREATE OUTPUT CSV FILE
        # ============================================================

        output_csv_file = os.path.join(
            LOG_FOLDER,
            f'summary_{filename}_{datetime_now}.csv'
        )

        with open(
            output_csv_file,
            'w',
            newline='',
            encoding='utf-8'
        ) as csvfile:

            writer = csv.writer(
                csvfile,
                lineterminator='\n'
            )

            writer.writerow([
                'Application Name',
                'Status',
                'Reason',
                'Log File Path',
                'Start Time',
                'End Time',
                'Total Time in Minutes'
            ])

        # ============================================================
        # CONSOLIDATED TXT FILE
        # ============================================================

        consolidated_txt_file = os.path.join(
            LOG_FOLDER,
            'consolidated_summary_.txt'
        )

        file_exists = os.path.exists(consolidated_txt_file)

        with open(
            consolidated_txt_file,
            'a',
            newline='',
            encoding='utf-8'
        ) as txtfile:

            writer = csv.writer(
                txtfile,
                lineterminator='\n'
            )

            if (
                not file_exists
                or os.path.getsize(consolidated_txt_file) == 0
            ):
                writer.writerow([
                    'Application Name',
                    'Status',
                    'Reason',
                    'Log File Path',
                    'Start Time',
                    'End Time',
                    'Total Time in Minutes',
                    'Node/Machine'
                ])

        # ============================================================
        # CREATE OUTPUT TXT FILE
        # ============================================================

        output_txt_file = os.path.join(
            LOG_FOLDER,
            f'summary_{filename}_{datetime_now}.txt'
        )

        with open(
            output_txt_file,
            'w',
            newline='',
            encoding='utf-8'
        ) as txtfile:

            writer = csv.writer(
                txtfile,
                lineterminator='\n'
            )

            writer.writerow([
                'Application Name',
                'Status',
                'Reason',
                'Log File Path',
                'Start Time',
                'End Time',
                'Total Time in Minutes'
            ])

        # ============================================================
        # READ APPLICATIONS FROM FILE
        # ============================================================

        with open(
            APPLICATIONS_FILE_PATH,
            'r',
            newline='',
            encoding='utf-8'
        ) as file:

            reader = csv.reader(
                file,
                delimiter=';'
            )

            rows = list(reader)

            if not rows:
                raise ValueError("Application file is empty.")

            header = rows[0]

            # Add Status column if it doesn't exist
            if len(header) < 3:
                header.append('Status')

            applications = []

            # NEW:
            # Keep completed applications separately
            completed_applications = []

            for row in rows[1:]:

                if len(row) < 2:
                    continue

                app_name = row[0].strip()
                app_id = row[1].strip()

                status = (
                    row[2].strip().lower()
                    if len(row) >= 3
                    else ""
                )

                # ====================================================
                # COMPLETED APPLICATION
                # ====================================================

                if status == "completed":

                    print(
                        f"Completed application - "
                        f"skipping analysis: {app_name} ({app_id})"
                    )

                    logging.info(
                        f"Completed application - "
                        f"skipping analysis: {app_name} ({app_id})"
                    )

                    completed_applications.append([
                        app_name,
                        app_id
                    ])

                    continue

                # ====================================================
                # APPLICATIONS THAT NEED ANALYSIS
                # ====================================================

                applications.append([
                    app_name,
                    app_id
                ])

        # ============================================================
        # CHECK DUPLICATE APPLICATION IDs
        # ============================================================

        duplicates = check_duplicate_app_ids(applications)

        if duplicates:

            logging.error(
                'Duplicate Application IDs Found......'
            )

            print(
                'Duplicate Application IDs Found......'
            )

            for app_id in duplicates:

                logging.error(
                    f'Duplicate Application ID - {app_id}'
                )

                print(
                    f'Duplicate Application ID - {app_id}'
                )

            print(
                "Program stopped Because Duplicate "
                "Application IDs Found!"
            )

            raise ValueError(
                "Program stopped Because Duplicate "
                "Application IDs Found!"
            )

        # ============================================================
        # ADD COMPLETED APPLICATIONS TO CONSOLIDATED FILES
        # ============================================================

        for app_name, app_id in completed_applications:

            status = "Completed"
            reason = "N/A"
            log_file_path = "N/A"
            completed_start_time = "N/A"
            completed_end_time = "N/A"
            completed_execution_time = "N/A"

            # --------------------------------------------------------
            # Consolidated CSV + TXT
            # Use lock because multiple threads may also write
            # to the same consolidated files.
            # --------------------------------------------------------

            with consolidated_lock:

                # -------------------------
                # Consolidated CSV
                # -------------------------

                with open(
                    consolidated_csv_file,
                    'a',
                    newline='',
                    encoding='utf-8'
                ) as csvfile:

                    writer = csv.writer(
                        csvfile,
                        lineterminator='\n'
                    )

                    writer.writerow([
                        app_name,
                        status,
                        reason,
                        log_file_path,
                        completed_start_time,
                        completed_end_time,
                        completed_execution_time,
                        filename
                    ])

                # -------------------------
                # Consolidated TXT
                # -------------------------

                with open(
                    consolidated_txt_file,
                    'a',
                    newline='',
                    encoding='utf-8'
                ) as txtfile:

                    writer = csv.writer(
                        txtfile,
                        lineterminator='\n'
                    )

                    writer.writerow([
                        app_name,
                        status,
                        reason,
                        log_file_path,
                        completed_start_time,
                        completed_end_time,
                        completed_execution_time,
                        filename
                    ])

            print(
                f"Added completed application to consolidated files: "
                f"{app_name} ({app_id})"
            )

            logging.info(
                f"Added completed application to consolidated files: "
                f"{app_name} ({app_id})"
            )

        # ============================================================
        # RECORD START TIME
        # ============================================================

        start_time = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        logging.info(
            f'Start Time: {start_time}'
        )

        # ============================================================
        # VALIDATE MAX_BATCHES
        # ============================================================

        if MAX_BATCHES > 20 or MAX_BATCHES <= 0:

            print(
                'Program stopped because MAX_BATCHES is Invalid! '
                'Please update value of MAX_BATCHES between 1 to 20 '
                'in Config/config.properties file.'
            )

            exit(0)

        # ============================================================
        # IF APPLICATIONS ARE LESS THAN MAX_BATCHES
        # ============================================================

        if len(applications) < MAX_BATCHES:
            MAX_BATCHES = len(applications)

        # ============================================================
        # DIVIDE APPLICATIONS INTO BATCHES
        # ============================================================

        batch_size = math.ceil(
            len(applications) / MAX_BATCHES
        )

        num_batches = MAX_BATCHES

        batches = [
            applications[
                i * batch_size:
                min(
                    (i + 1) * batch_size,
                    len(applications)
                )
            ]
            for i in range(num_batches)
        ]

        for i, batch in enumerate(batches):

            print(
                f"Batch-{i+1}: "
                f"Size-{len(batch)}\n"
                f"{batch}\n"
            )

        # ============================================================
        # PROCESS BATCHES USING MULTI-THREADING
        # ============================================================

        threads = []

        for i, batch in enumerate(
            batches,
            start=1
        ):

            thread = threading.Thread(
                target=process_batch,
                args=(
                    batch,
                    i,
                    output_txt_file,
                    output_csv_file,
                    RESULTS,
                    SOURCES,
                    HIGHLIGHT_EXE,
                    ANALYZER_DIR,
                    PERL,
                    URL,
                    TOKEN,
                    COMPANY_ID,
                    IGNORED_DIR,
                    IGNORED_PATHS,
                    IGNORED_FILES,
                    Keyword_Scan,
                    APPLICATIONS_FILE_PATH,
                    consolidated_csv_file,
                    consolidated_txt_file,
                    filename
                )
            )

            threads.append(thread)

        # ============================================================
        # START THREADS
        # ============================================================

        for t in threads:
            t.start()

        # ============================================================
        # WAIT FOR ALL THREADS
        # ============================================================

        for thread in threads:
            thread.join()
        # Remove empty rows from consolidated files
        remove_empty_rows(consolidated_csv_file)
        remove_empty_rows(consolidated_txt_file)
        # ============================================================
        # RECORD END TIME
        # ============================================================

        end_time = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        logging.info(
            f'End Time: {end_time}'
        )

    except Exception as e:

        print(e)

        logging.error(
            f'{e}'
        )

if __name__ == "__main__":
    main()
