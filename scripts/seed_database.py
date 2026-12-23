from backend.app.database import catalogue, seed

if __name__ == "__main__":
    seed()
    print(
        len(catalogue("restaurants")),
        "restaurants,",
        len(catalogue("dishes")),
        "dishes",
    )
