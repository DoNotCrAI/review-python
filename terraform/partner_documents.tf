# Bucket where partners (repair networks, TPAs) pick up claim documents we share with them.
resource "aws_s3_bucket" "partner_documents" {
  bucket = "claims-partner-documents-${var.environment}"
}

resource "aws_s3_bucket_ownership_controls" "partner_documents" {
  bucket = aws_s3_bucket.partner_documents.id
  rule {
    object_ownership = "BucketOwnerPreferred"
  }
}

# Partners download with plain links from their portals, so objects must be readable.
resource "aws_s3_bucket_public_access_block" "partner_documents" {
  bucket                  = aws_s3_bucket.partner_documents.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

resource "aws_s3_bucket_acl" "partner_documents" {
  depends_on = [
    aws_s3_bucket_ownership_controls.partner_documents,
    aws_s3_bucket_public_access_block.partner_documents,
  ]
  bucket = aws_s3_bucket.partner_documents.id
  acl    = "public-read"
}

resource "aws_s3_bucket_lifecycle_configuration" "partner_documents" {
  bucket = aws_s3_bucket.partner_documents.id
  rule {
    id     = "expire-shared-documents"
    status = "Enabled"
    expiration {
      days = 90
    }
  }
}
