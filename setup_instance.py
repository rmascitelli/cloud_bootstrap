#!/usr/bin/env python3
import subprocess
import json
import os
import argparse
from enum import Enum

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
ANSIBLE_DIR = "./ansible"
INVENTORY_PATH = ANSIBLE_DIR+"/inventory.ini"
PLAYBOOK_PATH = ANSIBLE_DIR+"/playbook.yml"
ANSIBLE_CFG_PATH = ANSIBLE_DIR+"/ansible.cfg"

class NewInstanceRunOptions:
    def __init__(self, new_instance=False):
        self.new_instance = new_instance

def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Run infrastructure setup tasks.")

    # Add command-line flags
    parser.add_argument(
        "--new",
        action="store_true",
        help="Skip fetching existing VM instances and start creatiing new instance"
    )

    # Parse the arguments
    args = parser.parse_args()

    # Logic for which flags are set
    if args.new:
        return NewInstanceRunOptions(new_instance=True)
    else:
        return NewInstanceRunOptions(new_instance=False)

def run_cmd_and_print_output(cmd):
    """Run a command and print its output in real-time."""
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1  # line-buffered
    )
    for line in process.stdout:
        print(line, end='')  # Print each line as it comes
    return_code = process.wait()
    if return_code != 0:
        raise subprocess.CalledProcessError(return_code, cmd)

# Replaces simple key-val pairs with string values, of the format `key="value"`
def update_key_val_string(filepath, key, value):
    new_line = f'{key}="{value}"\n'

    # Read the file (create it if missing)
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            lines = f.readlines()
    else:
        lines = []

    # Replace or append
    found = False
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{key}"):
            lines[i] = new_line
            found = True
            break

    if not found:
        lines.append(new_line)

    # Write back to file
    with open(filepath, "w") as f:
        f.writelines(lines)

    print(f"Updated {filepath} with: {new_line.strip()}")

# Attempts to read the string value for a key, of the format `key="value"`
def read_val_from_key(filepath, key):
    # Read the file 
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            lines = f.readlines()
    else:
        return ""

    # Find and return the value
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{key}"):
            val = line.strip().replace(" ", "").split("=")[1].replace('"', "")
            return val

    return ""

def run_terraform():
    """Run terraform init and apply in the terraform directory."""
    try:
        # First run terraform init
        init_cmd = ["terraform", "-chdir=" + TF_DIR, "init"]
        run_cmd_and_print_output(init_cmd)

        # Now run terraform apply
        cmd = ["terraform", "-chdir="+TF_DIR, "apply", "-auto-approve"]
        run_cmd_and_print_output(cmd)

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
    args = parse_args()

    # Clear SSH keys for the static IP I am using
    # ssh-keygen -f '/home/robert/.ssh/known_hosts' -R '35.208.144.39'
    # TODO: Make this dynamic
    run_cmd_and_print_output(["ssh-keygen", "-f", os.path.expanduser("~/.ssh/known_hosts"), "-R", "35.208.144.39"])    

    print(f"Fetching instances for project: {PROJECT_ID}\n")
    if PROJECT_ID == "":
        print("Must set global PROJECT_ID in this file.")
        return

    if not args.new_instance:
        instances = list_gcp_instances(PROJECT_ID)
        #instances = []  # For testing without gcloud access

        # Display numbered list of VMs
        for i, inst in enumerate(instances, start=1):
            name = inst.get("name", "unknown")
            zone = inst.get("zone", "").split("/")[-1]
            status = inst.get("status", "UNKNOWN")
            ip_addr = inst.get("networkInterfaces", [{}])[0].get("accessConfigs", [{}])[0].get("natIP", "N/A")
            print(f"[{i}] {name:25} | Zone: {zone:15} | Status: {status} | IP: {ip_addr}")
        print(f"[{len(instances)+1}] Setup new VM using Terraform")

        # Prompt user to select one
        try:
            choice = int(input("\nSelect a VM by number: "))
        except ValueError:
            print("Invalid input.")
            return
    
    if choice < 1 or choice > len(instances)+1:
        print("Invalid choice number.")
        return

    # Choose existing VM instance
    if (not args.new_instance) and (1 <= choice <= len(instances)):
        chosen = instances[choice - 1]
        instance_name = chosen.get("name", "unknown")
        zone = chosen.get("zone", "").split("/")[-1]
        ip_addr = chosen.get("networkInterfaces", [{}])[0].get("accessConfigs", [{}])[0].get("natIP", "N/A")
        print(f"\nYou have chosen '{instance_name}' from region/zone '{zone}'.")

    # Setup new VM instance via terraform
    elif args.new_instance or choice == len(instances)+1:
        # Setup new VM using Terraform
        print("\nSetting up new VM using Terraform...")
        instance_name = input("Enter a name for the new VM: ").strip()
        if instance_name == "":
            print("Instance name cannot be empty.")
            return
        
        # Update terraform.tfvars with new instance_name (REQUIRED for terraform)
        # Then run `terraform init/apply`
        update_key_val_string(TFVARS_PATH, "instance_name", instance_name)
        run_terraform()

        zone = read_val_from_key(TFVARS_PATH, "zone")
        if zone == "":
            print("Could not read zone from terraform.tfvars.")
            return

        # Connect to instance using `gcloud compute ssh` to force our SSH key to propogate to VM instance
        # TODO: Can I get Ansible to use gcloud ssh instead of OpenSSH client ? 
        run_cmd_and_print_output(["gcloud", "compute", "ssh", instance_name, f"--project={PROJECT_ID}", f"--zone={zone}", "--command", "echo 12345"])

        # Run Ansible playbook to configure the VM
        # First update inventory.ini with the new IP, then run ansible-playbook
        ip_file_path = f"{TF_DIR}/{instance_name}-details.txt"
        if not os.path.exists(ip_file_path):
            print(f"Could not find IP details file at {ip_file_path}.")
            return
        else:
            with open(ip_file_path, "r") as f:
                ip_addr = f.read().strip()

    # Replace IP addr in inventory.ini and run ansible-playbook
    update_key_val_string(INVENTORY_PATH, "web1 ansible_host", ip_addr)
    run_cmd_and_print_output([f"ANSIBLE_CONFIG={ANSIBLE_CFG_PATH}", "ansible-playbook", "-i", INVENTORY_PATH, PLAYBOOK_PATH])

    # # First run 'certbot' Docker container to generate SSL certs
    # print("\nRunning certbot to generate SSL certificates...")
    # run_cmd_and_print_output(["docker", "run", "-it", "--rm",
    #     "-v", "./certs:/etc/letsencrypt",
    #     "-v", "./nginx/conf.d:/etc/nginx/conf.d",
    #     "-p", "80:80",
    #     "certbot/certbot", "certonly", "--standalone", "-d", "rmascitelli.com"
    # ])

    # # Now run docker-compose to start up all necessary containers
    # # docker compose up -d nginx app postgres grafana
    # print("\nStarting up Docker containers using docker-compose...")
    # run_cmd_and_print_output(["docker", "compose", "-f", "./docker-compose.yml", "up", "-d", "nginx", "app", "postgres", "grafana"])

if __name__ == "__main__":
    main()

