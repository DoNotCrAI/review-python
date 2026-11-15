resource "aws_db_subnet_group" "claims" {
  name       = "claims-${var.environment}"
  subnet_ids = var.private_subnet_ids
}

resource "aws_security_group" "db" {
  name   = "claims-db-${var.environment}"
  vpc_id = var.vpc_id

  ingress {
    description     = "Postgres from app"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.app_security_group_id]
  }
}

resource "aws_db_instance" "claims" {
  identifier                   = "claims-${var.environment}"
  engine                       = "postgres"
  engine_version               = "16.2"
  instance_class               = var.db_instance_class
  allocated_storage            = 200
  storage_encrypted            = true
  db_subnet_group_name         = aws_db_subnet_group.claims.name
  vpc_security_group_ids       = [aws_security_group.db.id]
  publicly_accessible          = false
  backup_retention_period      = 14
  deletion_protection          = true
  multi_az                     = true
  username                     = "claims"
  manage_master_user_password  = true
  performance_insights_enabled = true
  skip_final_snapshot          = false
  final_snapshot_identifier    = "claims-${var.environment}-final"
}
