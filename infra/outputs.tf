output "url" {
  value = "https://${aws_apprunner_service.cockpit.service_url}"
}

output "repositorio_ecr" {
  value = aws_ecr_repository.cockpit.repository_url
}
