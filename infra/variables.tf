variable "regiao" {
  type    = string
  default = "us-east-1"
}

variable "versao_da_imagem" {
  description = "Tag da imagem no ECR, por exemplo o hash curto do commit."
  type        = string
}

variable "arn_dos_usuarios" {
  description = "ARN do segredo no Secrets Manager com o TOML dos usuários (mesmo formato de config/usuarios_demo.toml)."
  type        = string
}

variable "orcamento_usd" {
  description = "Limite mensal. 1 instância de 1 vCPU e 2 GB ligada o mês todo custa perto de 50 dólares."
  type        = string
  default     = "60"
}

variable "email_do_alerta" {
  description = "Quem recebe o alerta de orçamento. Passe na linha de comando; não fica no repositório."
  type        = string
}
