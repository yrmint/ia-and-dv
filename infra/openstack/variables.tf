variable "image_id" {
  description = "Ubuntu image UUID"
  type        = string
}

variable "flavor_id" {
  description = "OpenStack flavor UUID"
  type        = string
}

variable "key_pair" {
  description = "SSH key pair name"
  type        = string
}

variable "network_name" {
  description = "OpenStack network"
  type        = string
}

variable "security_group" {
  description = "OpenStack security group"
  type        = string
}

variable "availability_zone" {
  description = "OpenStack availability zone"
  type        = string
  default     = "nova"
}