# FastAPI MongoDB Application

This project is a FastAPI application that connects to a MongoDB database. It provides a RESTful API for managing items, including CRUD operations.

## Project Structure

```
fastapi-mongo-app
├── app
│   ├── main.py                # Entry point of the FastAPI application
│   ├── api                    # API related files
│   │   ├── __init__.py
│   │   └── v1                 # Version 1 of the API
│   │       ├── __init__.py
│   │       ├── routers        # Contains route definitions
│   │       │   └── items.py
│   │       └── dependencies.py # Dependency functions for route handlers
│   ├── core                   # Core application settings
│   │   ├── __init__.py
│   │   └── config.py          # Configuration settings
│   ├── db                     # Database connection and models
│   │   ├── __init__.py
│   │   └── mongo.py           # MongoDB connection handling
│   ├── models                 # Data models
│   │   └── item.py
│   ├── schemas                # Pydantic schemas for validation
│   │   └── item.py
│   ├── crud                   # CRUD operations
│   │   └── item.py
│   └── utils                  # Utility functions
│       └── pagination.py
├── tests                      # Test cases for the application
│   ├── conftest.py
│   └── test_items.py
├── .env                       # Environment variables
├── .gitignore                 # Files to ignore in version control
├── requirements.txt           # Project dependencies
├── Dockerfile                 # Docker image instructions
├── docker-compose.yml         # Docker Compose configuration
├── pyproject.toml            # Project dependency management
└── README.md                  # Project documentation
```

## Setup Instructions

1. **Clone the repository:**
   ```
   git clone <repository-url>
   cd fastapi-mongo-app
   ```

2. **Create a virtual environment:**
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

3. **Install dependencies:**
   ```
   pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   Create a `.env` file in the root directory and add your MongoDB connection details:
   ```
   MONGODB_URL=mongodb://<username>:<password>@localhost:27017/<dbname>
   ```

5. **Run the application:**
   ```
   uvicorn app.main:app --reload
   ```

6. **Access the API:**
   Open your browser and go to `http://localhost:8000/docs` to see the interactive API documentation.

## Testing

To run the tests, use:
```
pytest
```

## Docker Setup

To run the application using Docker, use:
```
docker-compose up --build
```

## License

This project is licensed under the MIT License.