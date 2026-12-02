import os


class Config:
    DEBUG = False
    TESTING = False
    DATABASE_PATH = os.environ.get("DATABASE_PATH")
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRATION_MINUTES = 30


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    pass


class TestingConfig(Config):
    TESTING = True
