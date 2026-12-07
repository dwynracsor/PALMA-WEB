-- PALMA WEB - esquema de referencia (MySQL 8.4)
-- Fuente de verdad funcional: modelos/migraciones Django.
-- Este archivo documenta el modelo objetivo para el POS fruver.

CREATE DATABASE IF NOT EXISTS palma_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE palma_db;

CREATE TABLE rol (
  id_rol INT AUTO_INCREMENT PRIMARY KEY,
  nombre_rol VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE categoria (
  id_categoria INT AUTO_INCREMENT PRIMARY KEY,
  nombre_categoria VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE proveedor (
  id_proveedor INT AUTO_INCREMENT PRIMARY KEY,
  nombre_empresa VARCHAR(150) NOT NULL,
  nit VARCHAR(20) UNIQUE,
  telefono VARCHAR(20),
  email VARCHAR(150),
  direccion VARCHAR(200),
  ciudad VARCHAR(100),
  activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE producto (
  id_producto INT AUTO_INCREMENT PRIMARY KEY,
  sku_codigo_barras VARCHAR(50) UNIQUE,
  nombre_producto VARCHAR(150) NOT NULL,
  id_categoria INT NOT NULL,
  id_proveedor_principal INT NULL,
  tipo_venta ENUM('PESO','UNIDAD') NOT NULL,
  unidad_medida ENUM('G','KG','UND') NOT NULL,
  precio_venta DECIMAL(12,2) NOT NULL,
  contenido_neto_g DECIMAL(12,3) NULL,
  stock_minimo DECIMAL(12,3) NOT NULL DEFAULT 0,
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  fecha_creacion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (id_categoria) REFERENCES categoria(id_categoria),
  FOREIGN KEY (id_proveedor_principal) REFERENCES proveedor(id_proveedor)
);

CREATE TABLE inventario (
  id_inventario INT AUTO_INCREMENT PRIMARY KEY,
  id_producto INT NOT NULL UNIQUE,
  stock_actual DECIMAL(12,3) NOT NULL DEFAULT 0,
  actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (id_producto) REFERENCES producto(id_producto)
);

CREATE TABLE caja_sesion (
  id_sesion_caja INT AUTO_INCREMENT PRIMARY KEY,
  id_empleado INT NOT NULL,
  fecha_apertura DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  fecha_cierre DATETIME NULL,
  monto_inicial DECIMAL(12,2) NOT NULL DEFAULT 0,
  monto_final_esperado DECIMAL(12,2) NULL,
  monto_final_real DECIMAL(12,2) NULL,
  estado ENUM('ABIERTA','CERRADA') NOT NULL DEFAULT 'ABIERTA',
  observacion VARCHAR(255) NULL
);

CREATE TABLE cliente (
  id_cliente INT AUTO_INCREMENT PRIMARY KEY,
  nombre_cliente VARCHAR(150) NOT NULL DEFAULT 'Consumidor final',
  documento_identidad VARCHAR(20) UNIQUE,
  telefono VARCHAR(20),
  email VARCHAR(150),
  direccion VARCHAR(200)
);

CREATE TABLE factura (
  id_factura INT AUTO_INCREMENT PRIMARY KEY,
  numero_factura VARCHAR(30) NOT NULL UNIQUE,
  id_sesion_caja INT NOT NULL,
  id_empleado INT NOT NULL,
  id_cliente INT NOT NULL,
  fecha_factura DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  subtotal DECIMAL(12,2) NOT NULL DEFAULT 0,
  descuento DECIMAL(12,2) NOT NULL DEFAULT 0,
  total DECIMAL(12,2) NOT NULL DEFAULT 0,
  metodo_pago ENUM('EFECTIVO','TRANSFERENCIA','TARJETA') NOT NULL DEFAULT 'EFECTIVO',
  monto_recibido DECIMAL(12,2) NOT NULL DEFAULT 0,
  cambio DECIMAL(12,2) NOT NULL DEFAULT 0,
  estado ENUM('PAGADA','ANULADA') NOT NULL DEFAULT 'PAGADA'
);

CREATE TABLE detalle_factura (
  id_detalle INT AUTO_INCREMENT PRIMARY KEY,
  id_factura INT NOT NULL,
  id_producto INT NOT NULL,
  cantidad DECIMAL(12,3) NOT NULL,
  unidad_medida ENUM('G','KG','UND') NOT NULL,
  precio_unitario DECIMAL(12,2) NOT NULL,
  subtotal_linea DECIMAL(12,2) NOT NULL
);

CREATE TABLE factura_compra (
  id_factura_compra INT AUTO_INCREMENT PRIMARY KEY,
  numero_factura_proveedor VARCHAR(50) NOT NULL,
  id_proveedor INT NOT NULL,
  id_empleado INT NOT NULL,
  fecha_compra DATETIME NOT NULL,
  total_compra DECIMAL(12,2) NOT NULL DEFAULT 0,
  observacion VARCHAR(255) NULL
);

CREATE TABLE detalle_compra (
  id_detalle_compra INT AUTO_INCREMENT PRIMARY KEY,
  id_factura_compra INT NOT NULL,
  id_producto INT NOT NULL,
  cantidad DECIMAL(12,3) NOT NULL,
  unidad_medida ENUM('G','KG','UND') NOT NULL,
  costo_unitario DECIMAL(12,2) NOT NULL,
  subtotal_linea DECIMAL(12,2) NOT NULL
);

CREATE TABLE movimiento_inventario (
  id_movimiento INT AUTO_INCREMENT PRIMARY KEY,
  id_producto INT NOT NULL,
  tipo_movimiento ENUM('VENTA','COMPRA','MERMA','AJUSTE','ANULACION') NOT NULL,
  direccion ENUM('ENTRADA','SALIDA') NOT NULL,
  cantidad DECIMAL(12,3) NOT NULL,
  unidad_medida ENUM('G','KG','UND') NOT NULL,
  stock_antes DECIMAL(12,3) NOT NULL,
  stock_despues DECIMAL(12,3) NOT NULL,
  motivo ENUM('DANO','DESCOMPOSICION','VENCIMIENTO','AJUSTE_MANUAL','VENTA','COMPRA','ANULACION') NULL,
  observacion VARCHAR(255) NULL,
  id_empleado INT NOT NULL,
  id_factura INT NULL,
  id_factura_compra INT NULL,
  fecha_movimiento DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
