# Secure REST API

A secure REST API built with **FastAPI**, **PostgreSQL**, and **SQLAlchemy**. The project implements JWT-based authentication, role-based authorization, and CRUD operations for orders, alongside read-only product endpoints.

## Features

- User registration and login
- JWT access-token authentication
- Password hashing with bcrypt
- Role-based access control
- User-specific order ownership
- Administrator access to all orders
- Order creation, retrieval, updating, and deletion
- Order status transition validation
- Read-only product endpoints
- Product filtering and pagination
- PostgreSQL database integration
- Request and response validation with Pydantic v2
- Automated tests with pytest
- Interactive API documentation

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.14 | Programming language |
| FastAPI | REST API framework |
| PostgreSQL 16 | Relational database |
| SQLAlchemy | ORM and database operations |
| Psycopg 3 | PostgreSQL driver |
| Pydantic v2 | Data validation and serialization |
| Pydantic Settings | Environment-based configuration |
| python-jose | JWT creation and validation |
| Passlib and bcrypt | Password hashing |
| Uvicorn | ASGI server |
| pytest | Automated testing |
| HTTPX | HTTP testing support |

## Project Structure

```text
secure-rest-api/
├── app/
│   ├── api/
│   │   ├── auth.py
│   │   ├── deps.py
│   │   ├── orders.py
│   │   └── products.py
│   ├── core/
│   │   ├── config.py
│   │   └── security.py
│   ├── db/
│   │   ├── base.py
│   │   ├── database.py
│   │   └── session.py
│   ├── models/
│   │   ├── user.py
│   │   ├── product.py
│   │   └── order.py
│   ├── schemas/
│   │   ├── user.py
│   │   ├── product.py
│   │   ├── order.py
│   │   └── token.py
│   ├── services/
│   └── main.py
├── scripts/
│   ├── check_db.py
│   ├── schema.sql
│   └── seed.sql
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Requirements

Before running the project, install:

- Python 3.14 or compatible version
- PostgreSQL 16
- Git
- pip

Docker can be used to run PostgreSQL locally.

## Installation

### 1. Clone the repository

Replace the placeholder with your repository URL.

```bash
git clone <repository-url>
cd secure-rest-api
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
```

Activate it:

**macOS / Linux**

```bash
source .venv/bin/activate
```

**Windows**

```powershell
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Environment Configuration

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Configure the environment variables:

```dotenv
APP_NAME=Secure REST API
DEBUG=false

DB_HOST=localhost
DB_PORT=5432
DB_NAME=secure_api
DB_USER=secure_api_user
DB_PASSWORD=your_database_password

SECRET_KEY=your_strong_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Configuration details:

| Variable | Description |
|---|---|
| `APP_NAME` | Application name |
| `DEBUG` | Enables or disables debug mode |
| `DB_HOST` | PostgreSQL host |
| `DB_PORT` | PostgreSQL port |
| `DB_NAME` | Database name |
| `DB_USER` | Database username |
| `DB_PASSWORD` | Database password |
| `SECRET_KEY` | Secret used for JWT signing |
| `ALGORITHM` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |

**Security notes:**
- Never commit `.env` to version control.
- Generate a strong, random `SECRET_KEY`.
- Do not use example credentials in production.
- Keep database credentials out of source code.

## Database Setup

Create a dedicated PostgreSQL database and application user.

The application should connect using a database role with only the privileges required by the API.

The SQL scripts are located in:

```text
scripts/schema.sql
scripts/seed.sql
```

- `schema.sql` defines the database schema.
- `seed.sql` inserts sample data.

**Important:** These scripts contain destructive database operations, including table drops and truncation. Review them before execution and use only a dedicated development database. Never run them against a database containing unrelated or production data.

After configuring the database, verify connectivity:

```bash
python -m scripts.check_db
```

A successful connection reports the connected database user, database name, and PostgreSQL version.

## Running the Application

Start the development server:

```bash
uvicorn app.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

### API Documentation

FastAPI provides interactive documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### Health Check

```http
GET /health
```

Example response:

```json
{
  "status": "healthy"
}
```

## API Endpoints

### Authentication

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| POST | `/auth/register` | Register a new user | Not required |
| POST | `/auth/login` | Authenticate and obtain a JWT | Not required |

Registration requires an email address, full name, and password.

Login uses OAuth2 password form fields and returns an access token.

### Products

Product endpoints are read-only.

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| GET | `/products/` | List products | Required |
| GET | `/products/{product_id}` | Retrieve a product | Required |

#### Product Filtering and Pagination

The product listing endpoint supports the following query parameters:

| Parameter | Default | Constraints | Description |
|---|---:|---|---|
| `limit` | 20 | 1–100 | Maximum number of products |
| `offset` | 0 | 0 or greater | Number of products to skip |
| `category` | None | 1–100 characters | Exact-match category filter |

Example:

```http
GET /products/?limit=10&offset=0&category=electronics
```

The API returns products in deterministic ID order.

### Orders

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| POST | `/orders/` | Create an order | Required |
| GET | `/orders/` | List accessible orders | Required |
| PATCH | `/orders/{order_id}` | Update an order | Required |
| DELETE | `/orders/{order_id}` | Delete an order | Required |

The order listing endpoint supports:

| Parameter | Default | Constraints | Description |
|---|---:|---|---|
| `limit` | 20 | 1–100 | Maximum number of orders |
| `offset` | 0 | 0 or greater | Number of orders to skip |

Example:

```http
GET /orders/?limit=20&offset=0
```

Orders are returned in descending creation-time order, with the order ID used as a secondary sort key.

## Authentication and Authorization

The API uses JSON Web Tokens (JWT) for authentication.

After successful login, the client receives an access token. Include that token in subsequent authenticated requests:

```http
Authorization: Bearer <access_token>
```

The API validates the token and identifies the current user before allowing access to protected endpoints.

### User Roles

The application supports three roles:

| Role | Description |
|---|---|
| `customer` | Can manage their own orders |
| `member` | Can manage their own orders |
| `admin` | Has administrative access to orders |

Product endpoints require authentication.

### Order Ownership and Permissions

- Customers and members can create orders and access only their own orders.
- Administrators can access orders belonging to all users.
- Customers and members can update the quantity of their own pending orders.
- Customers and members can cancel their own pending orders.
- Administrators can update orders belonging to any user, subject to the permitted status transitions.
- All three roles can delete orders, but customers and members can delete only their own orders.
- Attempts by non-administrators to access another user's order through update or delete endpoints return `404 Not Found`.
- Order ownership is determined by the authenticated user, not by client-supplied user IDs.

## Order Status Rules

Supported statuses:

- `pending`
- `paid`
- `shipped`
- `delivered`
- `cancelled`

### Administrator Status Transitions

| Current status | Allowed next statuses |
|---|---|
| `pending` | `paid`, `cancelled` |
| `paid` | `shipped`, `cancelled` |
| `shipped` | `delivered` |
| `delivered` | None |
| `cancelled` | None |

Customers and members can cancel their own pending orders but cannot perform other status transitions. They can update quantities only while an order is pending.

Administrators can update quantities and perform only the transitions listed above.

## Request Validation

Pydantic schemas validate incoming requests and serialize outgoing responses.

Validation includes:

- Required fields and data types
- Email format validation
- Password length and bcrypt byte-length limits
- Positive product IDs and order quantities
- Non-negative product prices and stock
- Decimal precision for monetary values
- Valid order status values
- Rejection of unexpected fields in order creation and update requests
- Rejection of explicit null values for order update fields

Invalid requests return appropriate HTTP validation errors.

## Error Handling

The API uses standard HTTP status codes.

| Status | Meaning |
|---|---|
| `200 OK` | Request completed successfully |
| `201 Created` | Resource created successfully |
| `204 No Content` | Resource deleted successfully |
| `401 Unauthorized` | Missing or invalid authentication |
| `403 Forbidden` | Authenticated user is not permitted to perform the operation |
| `404 Not Found` | Requested resource does not exist or is not accessible |
| `409 Conflict` | Resource conflict, such as duplicate registration email |
| `422 Unprocessable Entity` | Request validation failed |
| `500 Internal Server Error` | Unexpected server-side failure |

## Running Tests

Run the complete automated test suite:

```bash
python -m pytest -v
```

Run an individual test module:

```bash
python -m pytest tests/test_auth.py -v
```

The test suite covers:

- User and product schemas
- Order schemas and validation
- Database session configuration
- Password hashing and verification
- JWT creation and validation
- Login and registration
- Authentication dependencies
- Role-based authorization
- Product endpoints
- Order CRUD operations
- Order ownership restrictions
- Order status transition rules

**Latest verified test result:** 142 tests passed.

## Security Considerations

The project implements several security controls:

- Passwords are hashed rather than stored in plaintext.
- Passwords exceeding bcrypt's 72-byte input limit are rejected.
- JWTs are signed using a configurable secret key and algorithm.
- Access tokens have a configurable expiration time.
- Protected endpoints require valid authentication.
- Role-based authorization restricts administrative operations.
- Order ownership is checked against the authenticated user.
- Request payloads are validated before database operations.
- Database access uses environment-based credentials.
- Product endpoints do not expose write operations.

For production deployment, additional measures should include HTTPS, secret management, rate limiting, monitoring, database backups, and a documented token revocation strategy.

## Project Scope and Limitations

This project focuses on authentication, authorization, database integration, request validation, and order management.

The current implementation does not include:

- Payment processing
- Inventory reservation or automatic stock deduction
- Refresh tokens
- Password reset workflows
- Email verification
- Rate limiting
- A frontend application

These features can be considered future improvements.

## License

No license has been specified for this project yet.