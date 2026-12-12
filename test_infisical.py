from app.core.config import get_infisical_connection
from infisical_sdk import InfisicalSDKClient


SECRET_NAMES = (
    "DATABASE_URL",
    "JWT_SECRET_KEY",
    "JWT_ALGORITHM",
    "JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
)


def main() -> None:
    connection = get_infisical_connection()
    if connection is None:
        raise RuntimeError("Set the INFISICAL_* settings in .env before running this check.")

    client = InfisicalSDKClient(host=connection.site_url)
    try:
        client.auth.universal_auth.login(
            client_id=connection.client_id,
            client_secret=connection.client_secret,
        )
        for secret_name in SECRET_NAMES:
            secret = client.secrets.get_secret_by_name(
                secret_name=secret_name,
                project_id=connection.project_id,
                environment_slug=connection.environment,
                secret_path=connection.secret_path,
            )
            if secret.secretValueHidden or not secret.secretValue.strip():
                raise RuntimeError(
                    f"Infisical did not return a readable value for '{secret_name}'."
                )
            print(f"Successfully retrieved: {secret_name}")

        print("Infisical connection test successful.")
    finally:
        client.close()


if __name__ == "__main__":
    main()
