output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "dynamodb_table_name" {
  value = aws_dynamodb_table.tickets.name
}

output "app_policy_arn" {
  value = aws_iam_policy.app.arn
}
