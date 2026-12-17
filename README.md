# Secure REST API

A secure REST API built with **FastAPI, PostgreSQL, SQLAlchemy, and Pydantic v2**. This project demonstrates REST API development, JWT authentication, role-based authorization, database integration, request validation, and transactional order management with concurrent inventory protection.

## Features

- User registration and authentication
- JWT access-token authentication
- Secure password hashing with bcrypt
- Role-based authorization (`customer`, `member`, `admin`)
- Current authenticated user endpoint
- User-specific order ownership
- Administrative access to orders belonging to all users
- Complete order CRUD operations
- Order status transition validation
- Atomic inventory reservation and restoration
- PostgreSQL row-level locking for concurrent inventory operations
- Read-only product endpoints
- Product filtering and pagination
- Request validation and response serialization with Pydantic v2
- PostgreSQL integration and concurrency tests
- Interactive API documentation
- Postman collection for API demonstration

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
├── postman_collection.json
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.14 or a compatible Python version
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

Activate the environment.

**macOS / Linux**

```bash
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Environment Configuration

Create a local environment file:

```bash
cp .env.example .env
```

Configure the variables in `.env`:

```dotenv
APP_NAME=Secure REST API
DEBUG=false

DB_HOST=localhost
DB_PORT=5432
DB_NAME=secure_api
DB_USER=secure_api_user
DB_PASSWORD=your_database_password

SECRET_KEY=your_strong_random_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### Environment Variables

| Variable | Description |
|---|---|
| `APP_NAME` | Application name |
| `DEBUG` | Enables or disables debug mode |
| `DB_HOST` | PostgreSQL host |
| `DB_PORT` | PostgreSQL port |
| `DB_NAME` | Application database name |
| `DB_USER` | Database username |
| `DB_PASSWORD` | Database password |
| `SECRET_KEY` | Secret used for JWT signing |
| `ALGORITHM` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |

### Security Requirements

- Never commit `.env` to version control.
- Generate a strong, randomly generated secret key.
- Do not use example credentials in production.
- Keep database credentials out of source code.
- Use HTTPS in production.
- Restrict database permissions to the minimum required by the application.

## Database Setup

The application uses PostgreSQL.

Create a dedicated application database and database user. The application user must have the permissions required by the API, including the necessary table and sequence privileges.

Database scripts are provided in:

```text
scripts/schema.sql
scripts/seed.sql
```

| Script | Purpose |
|---|---|
| `schema.sql` | Defines database tables, constraints, indexes, and related schema objects |
| `seed.sql` | Inserts sample users, products, orders, and other sample data |

**Important:** These scripts contain destructive database operations, including table drops. Review them before execution and use only a dedicated development database.

Never execute these scripts against an existing database containing unrelated or production data. They are not routine startup commands and should not be rerun against an already populated database.

### Database Connectivity Check

After configuring PostgreSQL and the environment variables, run:

```bash
python -m scripts.check_db
```

A successful check reports the connected database user, database name, and PostgreSQL version.

### Database Schema Management

This project currently uses SQL scripts and SQLAlchemy ORM metadata rather than Alembic migrations.

Schema changes should be managed through carefully reviewed SQL scripts and corresponding ORM model updates. Before provisioning a fresh environment, verify that the SQL schema and ORM metadata are aligned.

The integration-test database creates its tables from SQLAlchemy metadata. Therefore, passing integration tests does not independently verify that `schema.sql` is synchronized with the ORM models.

## Running the Application

Start the development server:

```bash
uvicorn app.main:app --reload
```

The API is available at:

```text
http://127.0.0.1:8000
```

### Interactive API Documentation

FastAPI automatically generates API documentation.

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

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

The health endpoint is a liveness check. It confirms that the application is responding but does not verify database readiness.

## API Endpoints

All protected endpoints require a valid JWT access token.

### Authentication

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| POST | `/auth/register` | Register a new user | Not required |
| POST | `/auth/login` | Authenticate and obtain an access token | Not required |
| GET | `/auth/me` | Retrieve the authenticated user's profile | Required |

Registration accepts an email address, password, and optional full name.

Login uses OAuth2 password form fields and returns a JWT access token.

Duplicate registration emails return `409 Conflict`.

### Products

Product endpoints are read-only.

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| GET | `/products/` | List products | Required |
| GET | `/products/{product_id}` | Retrieve a product | Required |

#### Product Filtering and Pagination

The product listing endpoint supports:

| Parameter | Default | Constraints | Description |
|---|---:|---|---|
| `limit` | 20 | 1–100 | Maximum number of products |
| `offset` | 0 | 0 or greater | Number of products to skip |
| `category` | None | 1–100 characters | Exact-match category filter |

Example:

```http
GET /products/?limit=10&offset=0&category=Electronics
```

Products are returned in ascending ID order to provide deterministic pagination.

### Orders

| Method | Endpoint | Description | Authentication |
|---|---|---|---|
| POST | `/orders/` | Create an order | Required |
| GET | `/orders/` | List accessible orders | Required |
| GET | `/orders/{order_id}` | Retrieve a specific order | Required |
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

Orders are returned in descending creation-time order, using the order ID as a secondary sort key.

## Authentication and Authorization

The API uses JSON Web Tokens (JWT) for authentication.

After successful login, the client receives an access token. Include it in subsequent authenticated requests:

```http
Authorization: Bearer <access_token>
```

The API validates the token and retrieves the current user from the database before granting access to protected endpoints.

This database lookup ensures that authorization uses the user's current account and role information.

### User Roles

The application supports three roles:

| Role | Permissions |
|---|---|
| `customer` | Create and manage their own orders |
| `member` | Create and manage their own orders |
| `admin` | Administrative access to orders belonging to all users |

All product endpoints require authentication.

### Order Ownership and Permissions

- Customers and members can create orders.
- Customers and members can list and access only their own orders.
- Administrators can list and access orders belonging to all users.
- Customers and members can change the quantity of their own pending orders.
- Customers and members can cancel their own pending orders.
- Administrators can update orders belonging to any user, subject to permitted status transitions and inventory rules.
- Orders can be deleted only when their status is `pending` or `cancelled`.
- Customers and members cannot update or delete another user's order.
- Attempts by non-administrators to access another user's order through the relevant order endpoints return `404 Not Found`.
- Order ownership is determined by the authenticated user, not by client-supplied user IDs.

## Order Status Rules

Supported statuses:

- `pending`
- `paid`
- `shipped`
- `delivered`
- `cancelled`

### Administrator Status Transitions

| Current Status | Allowed Next Statuses |
|---|---|
| `pending` | `paid`, `cancelled` |
| `paid` | `shipped`, `cancelled` |
| `shipped` | `delivered` |
| `delivered` | None |
| `cancelled` | None |

Customers and members can cancel their own pending orders but cannot perform other status transitions.

Customers and members can change order quantities only while an order is pending.

Administrators can change quantities and perform only the status transitions defined above.

### Order Deletion Rules

Orders can be deleted only when their status is:

- `pending`
- `cancelled`

Deleting an eligible pending order restores its reserved inventory.

Deleting a cancelled order does not restore inventory again because cancellation has already restored it.

Deleting orders with `paid`, `shipped`, or `delivered` status returns `409 Conflict`.

## Inventory Management and Concurrency

Inventory management is implemented transactionally to prevent overselling.

### Order Creation

When an order is created:

1. The API locks the corresponding product row using PostgreSQL `SELECT ... FOR UPDATE`.
2. It checks the available stock.
3. It rejects the request if insufficient stock is available.
4. It decreases product stock by the requested quantity.
5. It creates the order.
6. It commits the transaction.

The inventory update and order creation occur within the same database transaction.

If an operation fails, the transaction is rolled back.

### Order Updates

When a pending order's quantity changes:

- Increasing quantity reserves additional stock.
- Decreasing quantity restores the difference.
- Insufficient stock causes the update to fail with `409 Conflict`.

When an eligible order is cancelled, its reserved inventory is restored.

### Concurrency Protection

PostgreSQL row-level locking serializes concurrent inventory modifications for the same product.

This prevents two concurrent order requests from successfully reserving the same available stock.

The test suite includes PostgreSQL-backed concurrency tests that exercise inventory locking and simultaneous order creation.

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
- Validation of pagination parameters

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
| `409 Conflict` | Resource conflict, such as duplicate registration email or insufficient inventory |
| `422 Unprocessable Entity` | Request validation failed |
| `500 Internal Server Error` | Unexpected server-side failure |

## Postman API Demonstration

A Postman collection is included in the repository:

```text
postman_collection.json
```

It contains nine requests demonstrating the main API workflow:

1. Register User
2. Login
3. Get Current User
4. List Products
5. Create Order
6. List Orders
7. Get Order by ID
8. Update Order
9. Delete Order

### Import the Collection

1. Open Postman.
2. Select **Import**.
3. Choose `postman_collection.json` from the project directory.
4. Import the `Secure REST API` collection.

### Configure Collection Variables

Open the collection's **Variables** tab and configure:

| Variable | Value |
|---|---|
| `base_url` | `http://127.0.0.1:8000` |
| `access_token` | Leave empty |
| `user_id` | Leave empty |
| `product_id` | Leave empty |
| `order_id` | Leave empty |

The login request automatically saves the returned JWT access token into the `access_token` collection variable.

The create-order request automatically saves the returned order ID into `order_id`.

### Run the Demonstration

Start the FastAPI application before sending requests.

Run the requests in this order:

1. **Register User:** Creates a demonstration account.
2. **Login:** Authenticates the account and stores the JWT.
3. **Get Current User:** Verifies authenticated user information.
4. **List Products:** Retrieves available products.
5. **Create Order:** Creates an order using an existing product ID.
6. **List Orders:** Retrieves the authenticated user's orders.
7. **Get Order by ID:** Retrieves the newly created order.
8. **Update Order:** Updates the order, for example by cancelling it.
9. **Delete Order:** Deletes the eligible order.

Registration can return `409 Conflict` if the demonstration email has already been registered. Use a different email address or an appropriate existing account when repeating the demonstration.

The collection uses the `product_id` variable for product selection. Set it to an existing product ID returned by the product listing request before creating an order.

For a complete demonstration of inventory behavior, compare product stock before creating an order, after creation, and after cancellation. Cancelling an order should restore its reserved inventory. Deleting an already-cancelled order must not restore the inventory a second time.

The collection contains demonstration credentials in its registration and login examples. Do not reuse these credentials for real accounts.

## Running Tests

Run the complete test suite:

```bash
python -m pytest -v
```

Run an individual test module:

```bash
python -m pytest tests/test_auth.py -v
```

The integration and concurrency tests use a separate PostgreSQL test database named `secure_api_test`.

The test fixtures verify the configured database name before creating or dropping test tables. Ensure this dedicated test database exists and is owned by the configured application database user before running the complete suite.

**Never configure the test database to point to a production or unrelated database.**

### Test Coverage

The automated test suite covers:

- User, product, and order schemas
- Database session configuration
- Password hashing and verification
- JWT creation, validation, and expiration
- Login and registration
- Authentication dependencies
- Current-user endpoint
- Role-based authorization
- Product endpoints and validation
- Order creation, listing, retrieval, updating, and deletion
- Order ownership restrictions
- Order status transition rules
- Inventory reservation and restoration
- PostgreSQL database integration
- Database row-level locking
- Concurrent order creation and inventory consistency

### Latest Verified Test Result

```text
181 passed
```

The latest recorded full test run completed successfully.

## Security Considerations

The project implements several security controls:

- Passwords are hashed rather than stored in plaintext.
- Passwords exceeding bcrypt's 72-byte input limit are rejected.
- JWTs are signed using a configurable secret key.
- JWT validation explicitly restricts the accepted signing algorithm to HS256.
- Access tokens have a configurable expiration time.
- Protected endpoints require valid authentication.
- Role-based authorization restricts administrative operations.
- Order ownership is checked against the authenticated user.
- Request payloads are validated before database operations.
- Inventory changes are protected by database transactions and row-level locks.
- Database credentials are loaded through environment-based configuration.
- Product endpoints do not expose write operations.

### Dependency Security

The current JWT implementation uses `python-jose`.

Dependency auditing has identified published security advisories affecting `python-jose` and its transitive dependency `ecdsa`. The application explicitly restricts JWT validation to HS256, which mitigates the specific algorithm-confusion condition associated with accepting other algorithms.

This restriction does not eliminate all dependency risk. Dependency advisories should be reviewed regularly, and the JWT implementation should be reassessed as part of ongoing maintenance.

## Project Scope and Limitations

The project focuses on authentication, authorization, database integration, validation, inventory consistency, and order management.

The current implementation does not include:

- Payment processing
- JWT refresh tokens
- Password reset workflows
- Email verification
- Rate limiting
- A frontend application
- A dedicated token revocation mechanism
- Alembic-based database migrations

These capabilities are outside the current project scope and can be considered future improvements.

## License

No license has been specified for this project yet.