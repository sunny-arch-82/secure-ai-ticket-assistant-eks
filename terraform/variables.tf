variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "project_name" {
  type    = string
  default = "secure-ai-ticket-assistant"
}

variable "ecr_repository_name" {
  type    = string
  default = "secure-ai-ticket-assistant"
}

variable "dynamodb_table_name" {
  type    = string
  default = "ai-ticket-history"
}
