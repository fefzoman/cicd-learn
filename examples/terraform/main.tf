terraform {
  required_version = ">= 1.4, < 2.0"
}

variable "retention_days" {
  type    = number
  default = 30
  validation {
    condition     = var.retention_days >= 7 && floor(var.retention_days) == var.retention_days
    error_message = "Retain at least seven whole days."
  }
}

resource "terraform_data" "registry_contract" {
  input = { retention_days = var.retention_days }
}
