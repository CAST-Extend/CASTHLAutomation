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
        forbidden_chars = ['\\', '/', ':', '*', '?', '"', '<', '>', '|','.']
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


def create_application_folders(
    mainframe_exclusion,
    mapping_sheet,
    repo_folder,
    output_folder,
    logger,
    summary_logger
):
    mapping_df = pd.read_excel(mapping_sheet)

    # ----------------------------------------------------
    # Save Original Application Name and Changed Application Name
    # ----------------------------------------------------

    app_name_mapping = (
        mapping_df[["Application"]]
        .dropna()
        .drop_duplicates()
        .copy()
    )

    app_name_mapping["Original Application Name"] = (
        app_name_mapping["Application"]
        .astype(str)
        .str.strip()
    )

    app_name_mapping["Changed Application Name"] = (
        app_name_mapping["Original Application Name"]
        .apply(clean_folder_name)
    )

    app_name_mapping = app_name_mapping[
        ["Original Application Name", "Changed Application Name"]
    ]

    # Save application name mapping into a separate sheet
    with pd.ExcelWriter(
        mapping_sheet,
        engine="openpyxl",
        mode="a",
        if_sheet_exists="replace"
    ) as writer:

        app_name_mapping.to_excel(
            writer,
            sheet_name="Application_Name_Mapping",
            index=False
        )

    logger.info(
        "Original and changed application names saved "
        "to 'Application_Name_Mapping' sheet."
    )

    # ----------------------------------------------------
    # Read exclusion applications
    # ----------------------------------------------------

    exclusion_df = pd.read_excel(
        mainframe_exclusion,
        sheet_name="MAINFRAME_EXCLUSIONS"
    )

    excluded_apps = (
        exclusion_df["Applications"]
        .astype(str)
        .str.strip()
        .apply(clean_folder_name)
        .tolist()
    )

    output_path = Path(output_folder)

    # ----------------------------------------------------
    # Get all applications from mapping sheet
    # ----------------------------------------------------

    mapping_apps = mapping_df["Application"].dropna().unique()

    log_path = r"F:\CAST\Tools\HLAutomationLog_MVP\logs.txt"

    # Save all mapped applications first
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(
            f"Total unique mapped applications: "
            f"{len(mapping_apps)}\n"
        )
        f.write("=" * 60 + "\n")

        for app in mapping_apps:
            f.write(f"{str(app).strip()}\n")

        f.write("\n" + "=" * 60 + "\n")
        f.write("APPLICATION PROCESSING LOG\n")

    # ----------------------------------------------------
    # Process applications
    # ----------------------------------------------------

    for app in mapping_apps:

        original_app = str(app).strip()
        clean_app = clean_folder_name(original_app)

        # Log application start
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\nStarting application: {clean_app}\n")

        try:

            # ----------------------------------------------------
            # Skip excluded applications
            # ----------------------------------------------------

            if clean_app in excluded_apps:
                logger.info(
                    f"Skipping excluded application: {clean_app}"
                )

                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(
                        f"Skipped application (excluded): "
                        f"{clean_app}\n"
                    )

                continue

            # ----------------------------------------------------
            # Get repositories for this application from mapping sheet
            # ----------------------------------------------------

            mapping_repos = (
                mapping_df[
                    mapping_df["Application"] == original_app
                ]["Repository"]
                .astype(str)
                .str.strip()
                .tolist()
            )

            # ----------------------------------------------------
            # Application folder in MVP/NAS
            # ----------------------------------------------------

            app_folder = output_path / clean_app

            # Create application folder if it doesn't exist
            if not app_folder.exists():

                app_folder.mkdir(parents=True)

                logger.info(
                    f"Application folder '{clean_app}' created."
                )

            # ----------------------------------------------------
            # Get repositories already present in MVP
            # ----------------------------------------------------

            output_repos = [
                folder.name
                for folder in app_folder.iterdir()
                if folder.is_dir()
            ]

            # ----------------------------------------------------
            # Compare repositories
            # ----------------------------------------------------

            repos_to_add = (
                set(mapping_repos) - set(output_repos)
            )

            common_repos = (
                set(mapping_repos) & set(output_repos)
            )

            repos_to_delete = (
                set(output_repos) - set(mapping_repos)
            )

            logger.info(
                f"\nApplication : {clean_app}"
            )

            logger.info(
                f"Repos to Add    : {repos_to_add}"
            )

            logger.info(
                f"Common Repos    : {common_repos}"
            )

            logger.info(
                f"Repos to Delete : {repos_to_delete}"
            )

            # ----------------------------------------------------
            # ADD
            # ----------------------------------------------------

            for repo in repos_to_add:

                source_repo = Path(repo_folder) / repo

                if source_repo.exists():

                    shutil.move(
                        str(source_repo),
                        str(app_folder)
                    )

                    logger.info(
                        f"[ADD] Repository '{repo}' "
                        f"moved to '{clean_app}'."
                    )

                    summary_logger.info(
                        f"{clean_app};{repo};Added"
                    )

                else:

                    logger.warning(
                        f"[ADD] Repository '{repo}' "
                        f"not found in extracted location."
                    )

                    summary_logger.info(
                        f"{clean_app};{repo};Failed"
                    )

            # ----------------------------------------------------
            # REPLACE / SKIP
            # ----------------------------------------------------

            repo_action_map = {}

            for index, row in mapping_df.iterrows():
                repo_name = str(row['Repository']).strip()
                action = str(row['Action']).strip()

                repo_action_map[repo_name] = action
            for repo in common_repos:

                source_repo = Path(repo_folder) / repo
                target_repo = app_folder / repo

                action = repo_action_map.get(repo, "").lower()

                if action == "replaced":

                    if source_repo.exists():

                        shutil.rmtree(target_repo)

                        shutil.move(
                            str(source_repo),
                            str(app_folder)
                        )

                        logger.info(
                            f"[REPLACE] Repository '{repo}' replaced."
                        )

                        summary_logger.info(
                            f"{clean_app};{repo};Replaced"
                        )

                    else:
                        logger.warning(
                            f"Source repository '{repo}' not found."
                        )

                        summary_logger.info(
                            f"{clean_app};{repo};Failed"
                        )

                elif action == "skipped":

                    logger.info(
                        f"[SKIP] Repository '{repo}' unchanged."
                    )

                    summary_logger.info(
                        f"{clean_app};{repo};Skipped"
                    )

            # ----------------------------------------------------
            # DELETE
            # ----------------------------------------------------

            for repo in repos_to_delete:

                target_repo = app_folder / repo

                if target_repo.exists():

                    shutil.rmtree(target_repo)

                    logger.info(
                        f"[DELETE] Repository '{repo}' "
                        f"removed from '{clean_app}'."
                    )

                    summary_logger.info(
                        f"{clean_app};{repo};Deleted"
                    )

            # ----------------------------------------------------
            # Log application completion
            # ----------------------------------------------------

            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"Completed application: {clean_app}\n")

        except Exception as e:

            logger.exception(
                f"Error processing application: {clean_app}"
            )

            with open(log_path, "a", encoding="utf-8") as f:
                f.write(
                    f"ERROR processing application: {clean_app}\n"
                )
                f.write(f"Error details: {str(e)}\n")

            summary_logger.info(
                f"{clean_app};N/A;Application_Error"
            )

            continue
