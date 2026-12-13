"""Chapter 26: A Holiday Collision — runnable verification lab."""

from treasury_sched.clocks import uk_india_oct25_2026_collision

def main() -> dict:
    return {"chapter": 26, **uk_india_oct25_2026_collision()}

if __name__ == "__main__":
    print(main())
