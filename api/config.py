"""
Configuration module
"""

from pydantic_settings import BaseSettings


class MainConfig(BaseSettings):
    """
    Config class.
    """

    API_PORT: int
    DOCKER_SUBNET_BASE: str
    DB_NAME: str
    MONGODB_URI: str
    POSTGRESDB_HOST: str
    POSTGRES_APP_USER: str
    POSTGRES_APP_PASSWORD: str


main_config = MainConfig()
