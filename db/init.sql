CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    price NUMERIC(10, 2) NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    product_name VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total_price NUMERIC(10, 2) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO products (name, price, stock)
SELECT * FROM (VALUES
    ('Cloud Compute Node', 120.00, 100),
    ('Managed Kubernetes Cluster', 250.00, 50),
    ('SSD Block Volume 100GB', 25.00, 200),
    ('Load Balancer Pro', 45.00, 80),
    ('Container Registry 500GB', 19.99, 150)
) AS v(name, price, stock)
WHERE NOT EXISTS (SELECT 1 FROM products);
