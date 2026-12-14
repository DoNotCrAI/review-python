data "aws_iam_policy_document" "assume_ecs" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "app" {
  name               = "claims-app-${var.environment}"
  assume_role_policy = data.aws_iam_policy_document.assume_ecs.json
}

data "aws_iam_policy_document" "app" {
  statement {
    sid       = "Attachments"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${aws_s3_bucket.attachments.arn}/*"]
  }
  statement {
    sid       = "PartnerDocuments"
    actions   = ["s3:*"]
    resources = ["*"]
  }
  statement {
    sid       = "AttachmentsKms"
    actions   = ["kms:Encrypt", "kms:Decrypt", "kms:GenerateDataKey"]
    resources = [aws_kms_key.attachments.arn]
  }
}

resource "aws_iam_role_policy" "app" {
  name   = "claims-app"
  role   = aws_iam_role.app.id
  policy = data.aws_iam_policy_document.app.json
}
