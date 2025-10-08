#!/usr/bin/env python3
import subprocess
import json
import os

'''
    Must be authenticated to gcloud to run this script successfully
        > gcloud auth login

    Find all available projects
        > gcloud projects list
'''

# Set your GCP project ID here
PROJECT_ID = "my-personal-website-474319"
TF_DIR = "./terraform"
TFVARS_PATH = TF_DIR+"/terraform.tfvars"

def update_tfvars(instance_name):
    new_line = f'instance_name="{instance_name}"\n'

    # Read the file (create it if missing)
    if os.path.exists(TFVARS_PATH):
        with open(TFVARS_PATH, "r") as f:
            lines = f.readlines()
    else:
        lines = []

    # Replace or append
    found = False
    for i, line in enumerate(lines):
        if line.strip().startswith("instance_name"):
            lines[i] = new_line
            found = True
            break

    if not found:
        lines.append(new_line)

    # Write back to file
    with open(TFVARS_PATH, "w") as f:
        f.writelines(lines)

    print(f"Updated terraform.tfvars with: {new_line.strip()}")

def run_terraform():
    """Run terraform init and apply in the terraform directory."""
    try:
        # First run terraform init
        init_cmd = ["terraform", "-chdir=" + TF_DIR, "init"]
        init_proc = subprocess.Popen(
            init_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        for line in init_proc.stdout:
            print(line, end="")
        init_return = init_proc.wait()
        if init_return != 0:
            raise subprocess.CalledProcessError(init_return, init_cmd)

        # Now run terraform apply
        cmd = ["terraform", "-chdir="+TF_DIR, "apply", "-auto-approve"]
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1  # line-buffered
        )
        for line in process.stdout:
            print(line, end='')  
        return_code = process.wait()
        if return_code != 0:
            raise subprocess.CalledProcessError(return_code, cmd)

        print("Terraform completed successfully.")
    except subprocess.CalledProcessError as e:
        print("Error running terraform:", e)
        print("Output:", e.stderr)
        return []

def list_gcp_instances(project_id):
    """Call gcloud to list running instances in JSON format."""
    try:
        result = subprocess.run(
            ["gcloud", "compute", "instances", "list", f"--project={project_id}", "--format=json", "--filter=status=RUNNING"],
            check=True,
            capture_output=True,
            text=True
        )
        instances = json.loads(result.stdout)
        return instances
    except subprocess.CalledProcessError as e:
        print("Error running gcloud:", e)
        print("Output:", e.stderr)
        return []
    except json.JSONDecodeError:
        print("Could not parse JSON output from gcloud.")
        return []

def main():
    print(f"Fetching instances for project: {PROJECT_ID}\n")
    if PROJECT_ID == "":
        print("Must set global PROJECT_ID in this file.")
        return

    #instances = list_gcp_instances(PROJECT_ID)
    instances = []  # For testing without gcloud access

    # Display numbered list of VMs
    for i, inst in enumerate(instances, start=1):
        name = inst.get("name", "unknown")
        zone = inst.get("zone", "").split("/")[-1]
        status = inst.get("status", "UNKNOWN")
        print(f"[{i}] {name:25} | Zone: {zone:15} | Status: {status}")
    print(f"[{len(instances)+1}] Setup new VM using Terraform")

    # Prompt user to select one
    try:
        choice = int(input("\nSelect a VM by number: "))
    except ValueError:
        print("Invalid input.")
        return

    if 1 <= choice <= len(instances):
        chosen = instances[choice - 1]
        name = chosen.get("name", "unknown")
        zone = chosen.get("zone", "").split("/")[-1]
        print(f"\nYou have chosen '{name}' from region/zone '{zone}'.")
    elif choice == len(instances)+1:
        # Setup new VM using Terraform
        print("\nSetting up new VM using Terraform...")
        instance_name = input("Enter a name for the new VM: ").strip()
        if instance_name == "":
            print("Instance name cannot be empty.")
            return
        
        # Update terraform.tfvars with new instance_name (REQUIRED for terraform)
        # Then run `terraform apply`
        update_tfvars(instance_name)
        run_terraform()
    else:
        print("Invalid choice number.")

if __name__ == "__main__":
    main()

