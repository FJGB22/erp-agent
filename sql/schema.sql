DROP TABLE IF EXISTS expenses, invoices, stock, products, branches CASCADE;

CREATE TABLE branches (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE products (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku  TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE stock (
    branch_id  INTEGER NOT NULL REFERENCES branches (id),
    product_id INTEGER NOT NULL REFERENCES products (id),
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (branch_id, product_id)
);

-- Amounts are whole rupiah, so BIGINT is exact and stays a plain int in Python.
CREATE TABLE invoices (
    id        INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES branches (id),
    customer  TEXT NOT NULL,
    amount    BIGINT NOT NULL CHECK (amount > 0),
    issued_on DATE NOT NULL,
    due_on    DATE NOT NULL CHECK (due_on >= issued_on),
    paid_on   DATE CHECK (paid_on >= issued_on)
);

CREATE TABLE expenses (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id  INTEGER NOT NULL REFERENCES branches (id),
    department TEXT NOT NULL,
    amount     BIGINT NOT NULL CHECK (amount > 0),
    spent_on   DATE NOT NULL
);

CREATE INDEX invoices_issued_on_idx ON invoices (issued_on);
CREATE INDEX invoices_due_on_idx ON invoices (due_on);
CREATE INDEX expenses_spent_on_idx ON expenses (spent_on);
