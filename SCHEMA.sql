SET GLOBAL event_scheduler = ON;

CREATE DATABASE legalizaciones;
USE DATABASE legalizaciones;
USE legalizaciones;

CREATE TABLE legalizaciones (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    fecha DATE NOT NULL,
    provider VARCHAR(150) NOT NULL,
    numero VARCHAR(50) NOT NULL,
    concepto VARCHAR(255),
    moneda VARCHAR(50) NOT NULL,  
    total_valor DECIMAL(14,2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    plantilla ENUM('Relaciones Publicas', 'Viaticos', 'Gestion Comercial'),
    numero_cuenta VARCHAR(50) not null,
	nit varchar(50) not null,
    
    UNIQUE KEY uq_legalizacion (provider, numero, fecha)
);



CREATE TABLE soportes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    legalizacion_id BIGINT UNSIGNED NOT NULL,
    contenido MEDIUMBLOB NOT NULL,   -- la imagen en binario (hasta 16 MB)
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_soportes_legalizacion (legalizacion_id),
    CONSTRAINT fk_soportes_legalizacion
        FOREIGN KEY (legalizacion_id) REFERENCES legalizaciones(id)
        ON DELETE CASCADE
);

create table plantillas (
	id int not null auto_increment primary key,
	plantilla LONGBLOB not null,
	nombre VARCHAR(50) not null
);


CREATE EVENT delete_soportes_mensual
ON SCHEDULE EVERY 1 MONTH
STARTS '2026-12-01 00:00:00'
DO
BEGIN
    DELETE FROM legalizaciones
    WHERE created_at < DATE_SUB(NOW(), INTERVAL 40 DAY);
END;
