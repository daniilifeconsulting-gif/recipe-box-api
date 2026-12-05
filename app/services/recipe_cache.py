from threading import RLock

from ..extensions import cache
from ..recipe_data import list_recipes_for_user


PUBLIC_RECIPES_KEY = "recipes:public:v1"
PUBLIC_CACHE_TIMEOUT = 60

cache_lock = RLock()


def get_cached_public_recipes():
    with cache_lock:
        cached = cache.get(PUBLIC_RECIPES_KEY)

        if cached is not None:
            return cached, "HIT"

        recipes = [
            recipe.to_dict()
            for recipe in list_recipes_for_user(None)
        ]

        cache.set(
            PUBLIC_RECIPES_KEY,
            recipes,
            timeout=PUBLIC_CACHE_TIMEOUT
        )

        return recipes, "MISS"


def invalidate_public_recipes():
    with cache_lock:
        cache.delete(PUBLIC_RECIPES_KEY)
