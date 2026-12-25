terraform {
  backend "gcs" {
    prefix = "databricks-postgres-project"
  }
}
