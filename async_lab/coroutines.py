import asyncio


async def inner():
    print("inner: start")
    await asyncio.sleep(1)
    print("inner: end")
    return "inner result"


async def outer():
    print("outer: before await inner")
    result = await inner()
    print("outer: after await inner, got:", result)
    return "outer result"


async def main():
    print("main: before await outer")
    final = await outer()
    print("main: after await outer, got:", final)


asyncio.run(main())
print("after asyncio.run")
