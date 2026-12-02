class Config:
    DEBUG = False
    TESTING = False
    DATABASE = "recipes.db"
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRATION_MINUTES = 30


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    pass


class TestingConfig(Config):
    TESTING = True
