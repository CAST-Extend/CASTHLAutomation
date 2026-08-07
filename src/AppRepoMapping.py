import os
import pandas as pd
import shutil
import logging
import configparser
import sys
from datetime import datetime
from pathlib import Path

def setup_logger(log_file):
    try:
        # Setup logger for migration process
        logger = logging.getLogger('migration_logger')
        logger.setLevel(logging.INFO)

        # Create file handler for migration log
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.INFO)

        # Create console handler for migration log
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)

        # Create formatter for migration log
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        # Add handlers to logger
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

        return logger
    except Exception as e:
        print(f"Error while executing setup_logger() function: {e}")

def create_summary_logger(summary_log_file):
    try:
        # Setup logger for application summary
        summary_logger = logging.getLogger('summary_logger')
        summary_logger.setLevel(logging.INFO)

        # Create file handler for summary log
        summary_handler = logging.FileHandler(summary_log_file)
        summary_handler.setLevel(logging.INFO)

        # Create formatter for summary log
        summary_formatter = logging.Formatter('%(asctime)s - %(message)s')
        summary_handler.setFormatter(summary_formatter)

        # Add file handler to summary logger
        summary_logger.addHandler(summary_handler)

        return summary_logger
    except Exception as e:
        print(f"Error while executing create_summary_logger() function: {e}")

def clean_folder_name(name):
    try:
        # Replace characters that are not allowed in directory names
        forbidden_chars = ['\\', '/', ':', '*', '?', '"', '<', '>', '|']
        for char in forbidden_chars:
            name = name.replace(char, '_')
        return name
    except Exception as e:
        print(f"Error while executing clean_folder_name() function: {e}")

def move_and_delete_folders(root_dir, logger):
    try:
        processed_dirs = set()  # To keep track of processed directories
        # Iterate over directories in root_dir
        for dirpath, dirnames, filenames in os.walk(root_dir):
            for dirname in dirnames[:]:  # Iterate over a copy of dirnames to allow modification
                source_dir = os.path.join(dirpath, dirname)
                destination_dir = os.path.dirname(source_dir)
                try:
                    # Check if the directory has already been processed
                    if source_dir in processed_dirs:
                        continue
                    # Check if the destination directory exists
                    if os.path.exists(destination_dir):
                        # Check if the directory already exists at the destination
                        if not os.path.exists(os.path.join(destination_dir, dirname)):
                            # Move the entire directory to its parent directory
                            if source_dir != root_dir:  # Skip root_dir itself
                                shutil.move(source_dir, destination_dir)
                                # logger.info(f"Directory '{source_dir}' moved to '{destination_dir}'.")
                                processed_dirs.add(source_dir)  # Add the directory to processed_dirs
                                # Delete the directory after successful move
                                os.rmdir(source_dir)
                        else:
                            pass
                        # Remove the directory from dirnames to prevent further iteration
                        dirnames.remove(dirname)
                    else:
                        logger.error(f"Destination path '{destination_dir}' does not exist.")
                except Exception as e:
                    logger.error(f"Failed to move directory '{source_dir}': {e}")
    except Exception as e:
        print(f"Error while executing move_and_delete_folders() function: {e}")

from pathlib import Path
import pandas as pd
import shutil

def delete_apps_folders_nas(mainframe, mapping_sheet, output_folder, logger):
    try:
        # Read exclusion sheet
        exclusion_df = pd.read_excel(
            mainframe,
            sheet_name="MAINFRAME_EXCLUSIONS"
        )

        # Read mapping sheet
        mapping_df = pd.read_excel(mapping_sheet)

        # Applications from mapping sheet
        mapping_apps = set(
            mapping_df["Application"]
            .dropna()
            .astype(str)
            .str.strip()
            .apply(clean_folder_name)
        )

        # Applications from exclusion sheet
        excluded_apps = set(
            exclusion_df["Applications"]
            .dropna()
            .astype(str)
            .str.strip()
            .apply(clean_folder_name)
        )

        # Applications in output folder
        output_path = Path(output_folder)

        output_apps = {
            folder.name
            for folder in output_path.iterdir()
            if folder.is_dir()
        }

        # Compare
        # Delete only applications that:
        # 1. Exist in output folder
        # 2. Are NOT present in mapping sheet
        # 3. Are NOT present in exclusion sheet
        apps_to_delete = sorted(
            output_apps - mapping_apps - excluded_apps
        )

        if not apps_to_delete:
            print("No application folders to delete.")
            return

        print(
            "\nThe following application folders are not present "
            "in the mapping sheet and are not excluded:"
        )

        for app in apps_to_delete:
            print(f" - {app}")

        choice = input(
            "\nDo you want to delete these folders? (yes/no): "
        ).strip().lower()

        if choice == "yes":
            for app in apps_to_delete:
                folder_path = output_path / app

                shutil.rmtree(folder_path)

                if logger:
                    logger.info(
                        f"Deleted application folder: {app}"
                    )
                else:
                    print(f"Deleted: {app}")

            print("Selected application folders deleted successfully.")

        else:
            print("Deletion skipped.")

    except Exception as e:
        if logger:
            logger.exception(
                f"Error in delete_apps_folders_nas(): {e}"
            )
        else:
            print(f"Error: {e}")


def create_application_folders(mainframe_exclusion,mapping_sheet, repo_folder, output_folder, logger, summary_logger):
    mapping_df = pd.read_excel(mapping_sheet)

    # Read exclusion applications
    exclusion_df = pd.read_excel(mainframe_exclusion, sheet_name="MAINFRAME_EXCLUSIONS")
    excluded_apps = (
        exclusion_df["Applications"]
        .astype(str)
        .str.strip()
        .apply(clean_folder_name)
        .tolist()
    )

    output_path = Path(output_folder)

    # Get all applications from mapping sheet
    mapping_apps = mapping_df["Application"].dropna().unique()

    for app in mapping_apps:

        original_app = str(app).strip()
        clean_app = clean_folder_name(original_app)

        # Skip excluded applications
        if clean_app in excluded_apps:
            logger.info(f"Skipping excluded application: {clean_app}")
            continue

        # Get repositories for this application from mapping sheet
        mapping_repos = (
            mapping_df[mapping_df["Application"] == original_app]["Repository"]
            .astype(str)
            .str.strip()
            .tolist()
        )

        # Application folder in MVP/NAS
        app_folder = output_path / clean_app

        # Create application folder if it doesn't exist
        if not app_folder.exists():
            app_folder.mkdir(parents=True)
            logger.info(f"Application folder '{clean_app}' created.")

        # Get repositories already present in MVP
        output_repos = [
            folder.name
            for folder in app_folder.iterdir()
            if folder.is_dir()
        ]

        # Compare repositories
        repos_to_add = set(mapping_repos) - set(output_repos)
        common_repos = set(mapping_repos) & set(output_repos)
        repos_to_delete = set(output_repos) - set(mapping_repos)

        logger.info(f"\nApplication : {clean_app}")
        logger.info(f"Repos to Add    : {repos_to_add}")
        logger.info(f"Common Repos    : {common_repos}")
        logger.info(f"Repos to Delete : {repos_to_delete}")

        # ----------------------------------------------------
        # ADD
        # ----------------------------------------------------
        for repo in repos_to_add:

            source_repo = Path(repo_folder) / repo

            if source_repo.exists():

                shutil.move(str(source_repo), str(app_folder))

                logger.info(f"[ADD] Repository '{repo}' moved to '{clean_app}'.")
                summary_logger.info(f"{clean_app};{repo};Added")

            else:
                logger.warning(f"[ADD] Repository '{repo}' not found in extracted location.")
                summary_logger.info(f"{clean_app};{repo};Failed")

        # ----------------------------------------------------
        # REPLACE / SKIP
        # ----------------------------------------------------
        for repo in common_repos:

            source_repo = Path(repo_folder) / repo
            target_repo = app_folder / repo

            # TODO:
            # Replace this with your last refresh/date/hash comparison
            repo_changed = False

            if repo_changed:

                shutil.rmtree(target_repo)

                if source_repo.exists():
                    shutil.move(str(source_repo), str(app_folder))

                logger.info(f"[REPLACE] Repository '{repo}' replaced.")
                summary_logger.info(f"{clean_app};{repo};Replaced")

            else:

                logger.info(f"[SKIP] Repository '{repo}' unchanged.")
                summary_logger.info(f"{clean_app};{repo};Skipped")

        # ----------------------------------------------------
        # DELETE
        # ----------------------------------------------------
        for repo in repos_to_delete:

            target_repo = app_folder / repo

            if target_repo.exists():
                shutil.rmtree(target_repo)

                logger.info(f"[DELETE] Repository '{repo}' removed from '{clean_app}'.")
                summary_logger.info(f"{clean_app};{repo};Deleted")

        # Read the mapping sheet
    #     mapping_df = pd.read_excel(mapping_sheet)
    #     output_folder = Path(output_folder)
    #     output_folder=[folder.name for folder in output_folder.iterdir() if folder.is_dir()]
    #     exclusion_list=pd.read_excel(mapping_sheet,sheet_name='MAINFRAME_EXCLUSIONS')
    #     # Loop through each row in the mapping sheet
    #     for index, row in exclusion_list.iterrows():
    #         app_name=str(row['Application']).strip()
    #     for index, row in mapping_df.iterrows():
    #         repo_name = str(row['Repository']).strip()
    #         app_name = str(row['Application']).strip()
    #         action = str(row['Action']).strip()
    #
    #         # Check if app_name is NaN
    #         if pd.isna(app_name):
    #             logger.warning(f"Skipping row {index + 1}: Application Name is missing.")
    #             continue
    #
    #         # Convert app_name to string to handle NaN
    #         app_name = str(app_name)
    #
    #         # Clean up the application name for folder creation
    #         app_folder_name = clean_folder_name(app_name)
    #
    #         # Create application folder if it doesn't exist
    #         app_folder_path = os.path.join(output_folder, app_folder_name)
    #         if not os.path.exists(app_folder_path):
    #             os.makedirs(app_folder_path)
    #             logger.info(f"Application folder '{app_name}' created.\n")
    #
    #         if action.lower() == "deleted":
    #             if os.path.exists(app_folder_path+'\\'+repo_name):
    #                 dir_to_delete = app_folder_path+'\\'+repo_name
    #                 command = f'rmdir /s /q "{dir_to_delete}"'
    #                 os.system(command)
    #                 logger.info(f"Repository '{repo_name}' is deleted from application folder '{app_name}'.\n")
    #
    #         if action.lower() == "skipped":
    #             logger.info(f"Repository '{repo_name}' is skipped.\n")
    #
    #         if action.lower() == "replaced":
    #             # Move entire directory from repo to application folder
    #             repo_folder_path = os.path.join(repo_folder, repo_name)
    #
    #             if os.path.exists(repo_folder_path) and os.path.isdir(repo_folder_path):
    #
    #                 dir_to_delete = app_folder_path+'\\'+repo_name
    #                 if os.path.exists(dir_to_delete):
    #                     command = f'rmdir /s /q "{dir_to_delete}"'
    #                     os.system(command)
    #
    #                 shutil.move(repo_folder_path, app_folder_path)
    #                 logger.info(f"Repository '{repo_name}' is replaced with its contents.\n")
    #
    #                 summary_logger.info(f"{app_name};{repo_name};Passed")
    #                 # Call the function to move and delete folders in the app folder
    #                 move_and_delete_folders(app_folder_path, logger)
    #             else:
    #                 logger.warning(f"Repository '{repo_name}' does not exist for application '{app_name}'.\n")
    #                 summary_logger.info(f"{app_name};{repo_name};Failed")
    #
    # except Exception as e:
    #     print(f"Error while executing create_application_folders() function: {e}")
