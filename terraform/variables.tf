variable "project_id" {
  description = "The GCP project ID"
  type        = string
  nullable    = false
}

variable "region" {
  description = "The GCP region"
  type        = string
  default     = "us-central1"
  nullable    = false
}

variable "zone" {
  description = "The GCP zone"
  type        = string
  default     = "us-central1-a"
  nullable    = false
}

variable "ssh_public_key_path" {
  description = "Path to the SSH public key for user 'leadwood'"
  type        = string
  default     = "/c/Users/mascl/.ssh/leadwood.pub"
  nullable    = false
}

variable "instance_name" {
  description = "The name of the GCP instance"
  type        = string
  nullable    = false
}
