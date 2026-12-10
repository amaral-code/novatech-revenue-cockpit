# App Runner com a imagem do Dockerfile, e um alarme de orçamento.
# Validado no CI (terraform validate) e NÃO aplicado: a conta AWS da série não tem cartão.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.regiao
  default_tags {
    tags = { projeto = "novatech-revenue-cockpit" }
  }
}

resource "aws_ecr_repository" "cockpit" {
  name                 = "novatech-revenue-cockpit"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_ecr_lifecycle_policy" "cockpit" {
  repository = aws_ecr_repository.cockpit.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "guarda só as 5 imagens mais novas"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 5 }
      action       = { type = "expire" }
    }]
  })
}

data "aws_iam_policy_document" "app_runner_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["build.apprunner.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "acesso_ecr" {
  name               = "cockpit-apprunner-ecr"
  assume_role_policy = data.aws_iam_policy_document.app_runner_assume.json
}

resource "aws_iam_role_policy_attachment" "acesso_ecr" {
  role       = aws_iam_role.acesso_ecr.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

# uma instância no máximo: é um painel interno, e o custo fica previsível
resource "aws_apprunner_auto_scaling_configuration_version" "cockpit" {
  auto_scaling_configuration_name = "cockpit-1-instancia"
  min_size                        = 1
  max_size                        = 1
  max_concurrency                 = 50
}

resource "aws_apprunner_service" "cockpit" {
  service_name                   = "novatech-revenue-cockpit"
  auto_scaling_configuration_arn = aws_apprunner_auto_scaling_configuration_version.cockpit.arn

  source_configuration {
    auto_deployments_enabled = false
    authentication_configuration {
      access_role_arn = aws_iam_role.acesso_ecr.arn
    }
    image_repository {
      image_identifier      = "${aws_ecr_repository.cockpit.repository_url}:${var.versao_da_imagem}"
      image_repository_type = "ECR"
      image_configuration {
        port = "8501"
        # os usuários reais vão no Secrets Manager, nunca no código
        runtime_environment_secrets = { COCKPIT_USUARIOS = var.arn_dos_usuarios }
      }
    }
  }

  instance_configuration {
    cpu    = "1024"
    memory = "2048"
  }

  health_check_configuration {
    protocol            = "HTTP"
    path                = "/_stcore/health"
    interval            = 10
    healthy_threshold   = 1
    unhealthy_threshold = 3
  }
}

resource "aws_budgets_budget" "mensal" {
  name         = "novatech-revenue-cockpit"
  budget_type  = "COST"
  limit_amount = var.orcamento_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.email_do_alerta]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.email_do_alerta]
  }
}
