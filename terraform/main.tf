terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  required_version = ">= 1.3"
}

provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

resource "google_compute_instance" "vm" {
  name         = var.instance_name
  machine_type = "e2-micro"
  zone         = var.zone

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12" # TODO: Should add customization for which OS distro to use
    }
  }

  network_interface {
    network = "default"

    access_config {
      # Assign your reserved static IP here
      nat_ip = "35.208.144.39"
      network_tier = "STANDARD"
    }
  }

  metadata = {
    # Inject SSH key for user 'leadwood'
    ssh-keys = "leadwood:${file(var.ssh_public_key_path)}"
  }

  tags = ["ansible-managed"]
}

resource "local_file" "vm_ip_file" {
  content  = google_compute_instance.vm.network_interface[0].access_config[0].nat_ip
  filename = "${path.module}/${var.instance_name}-details.txt"
}
