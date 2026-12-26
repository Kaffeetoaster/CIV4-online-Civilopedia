from config import INPUT_PATH, EXTRACTION_BRANCH, MKDOCS_OUTPUT_PATH, DOMAIN

from pathlib import Path
import logging

import subprocess
import sys
import shlex
import os

os.makedirs("logs", exist_ok=True)
logging.basicConfig(level=logging.INFO, filename="logs/deploy.log", filemode="a", format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)



def run(cmd, cwd, capture_output=False):
    cmd_list = shlex.split(cmd)
    print(f"\n$ {cmd}   (in {cwd})")
    return subprocess.run(cmd_list, cwd=cwd, check=True, capture_output=capture_output, text=True)

def check_for_changes(cwd):
    lines = run("git diff --cached --name-status", capture_output=True, cwd=cwd).stdout.strip().splitlines()
    if lines:
        added = sum(1 for line in lines if line.startswith("A"))
        modified = sum(1 for line in lines if line.startswith("M"))
        deleted = sum(1 for line in lines if line.startswith("D"))
        logger.info(f"Changes detected: {added} files added, {modified} modified, {deleted} deleted.")
        return True
    else:
        logger.info("No changes detected. Nothing to commit.")
        return False

def commit_changes(cwd, message):
    run(f'git commit -m {shlex.quote(message)}', cwd=cwd)
    sha = run("git rev-parse --short HEAD",capture_output=True, cwd=cwd).stdout.strip()
    logger.info(f"Committed {message}, commit {sha}")


try:
    # Step 1: update the forked mod repository to the latest upstream develop branch
    run("git switch develop", cwd=INPUT_PATH)
    run("git pull --ff-only upstream develop", cwd=INPUT_PATH)
    run("git push origin develop", cwd=INPUT_PATH)
    
    # Step 2: rebase local extraction branch onto develop and push the changes ro remote.
    run(f"git switch {EXTRACTION_BRANCH}", cwd=INPUT_PATH)
    run("git rebase develop", cwd=INPUT_PATH)
    run(f"git push --force-with-lease origin {EXTRACTION_BRANCH}", cwd=INPUT_PATH)
    
    # Step 3: pause to allow for manual export of pedia data
    print("Please export the pedia data from the mod and place it in the Export folder.")
    input("Press Enter after exporting the pedia data...")
    # after user input continue
    
    # Step 4: run main.py to parse the export and build the markdown files
    run(f"{sys.executable} main.py", cwd=Path(__file__).parent)
    
    # Step 5: run mkdocs build to build the site
    run("git switch main", cwd=MKDOCS_OUTPUT_PATH)
    run(f"{sys.executable} -m mkdocs build -d {shlex.quote(str(MKDOCS_OUTPUT_PATH))}", cwd=Path(__file__).parent)
    # Step 6: add CNAME file to the build output
    (Path(MKDOCS_OUTPUT_PATH) / "CNAME").write_text(f"{DOMAIN}\n")
    
    # Step 7: do git add . and log the number of changes made.
    run("git add .", cwd=MKDOCS_OUTPUT_PATH)
    
    # Step 8: check if there are actual any changes made. 
    # Important because a git commit with no changes will throw an error. 
    # Also for logging the changes made.
    has_changes = check_for_changes(cwd=MKDOCS_OUTPUT_PATH)
    
    # Step 9: if there are changes, commit and log the commit hash
    if has_changes:
        commit_changes(cwd=MKDOCS_OUTPUT_PATH, message="game update")
    
    # Step 10: push the changes. An empty push is harmless.
    run("git push", cwd=MKDOCS_OUTPUT_PATH)
    
except subprocess.CalledProcessError as e:
    logger.error(f"Deploy failed: {' '.join(e.cmd)} (exit code {e.returncode})\n{e.stderr or ''}")
    raise