resource "databricks_secret_scope" "gcp" {
  name                     = "gcp-cloudsql-secrets"
  initial_manage_principal = "users"
}

data "google_secret_manager_secret_version" "db_username" {
  secret  = var.db_username_secret
  version = "latest"
}

data "google_secret_manager_secret_version" "db_password" {
  secret  = var.db_password_secret
  version = "latest"
}

resource "databricks_secret" "username" {
  key          = "db_username"
  scope        = databricks_secret_scope.gcp.name
  string_value = data.google_secret_manager_secret_version.db_username.secret_data
}

resource "databricks_secret" "password" {
  key          = "db_password"
  scope        = databricks_secret_scope.gcp.name
  string_value = data.google_secret_manager_secret_version.db_password.secret_data
}
