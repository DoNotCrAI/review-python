terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.40"
    }
  }
  backend "s3" {
    bucket         = "claims-engine-tfstate"
    key            = "claims-engine/terraform.tfstate"
    region         = "eu-west-1"
    dynamodb_table = "claims-engine-tflock"
    encrypt        = true
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      service     = "claims-engine"
      environment = var.environment
    }
  }
}

data "aws_caller_identity" "current" {}
