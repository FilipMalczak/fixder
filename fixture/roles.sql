--
-- PostgreSQL database cluster dump
--

\restrict vdLmajnnu4w0j7JVtcwW4ITUMEkE3udYLYCkgnQtM7hPcAyQt6pAJYCDGBIZg4T

SET default_transaction_read_only = off;

SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;

--
-- Roles
--

CREATE ROLE fider_admin;
ALTER ROLE fider_admin WITH SUPERUSER INHERIT CREATEROLE CREATEDB LOGIN REPLICATION BYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:F7LO18//zs96wwxP1jABhw==$rsT1KYBj21ekR/YyiE6LRgpu7SCCHRsFeZmDz6kKwC0=:Ipm3MoTbOYG7ICZMwvFrr9jseGeCw0Kbwx9EicLwhOM=';
CREATE ROLE fider_ro;
ALTER ROLE fider_ro WITH NOSUPERUSER INHERIT NOCREATEROLE NOCREATEDB LOGIN NOREPLICATION NOBYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:jc0FFO3iUJGwmnNbz5RzMg==$NIoxnsgnCbhrwy0m1DHgzU+PpUAY4PQSm3pZ2W5S+pw=:3foXzygldP2k5Otw6xDJklXOpV2J1Yu3ta8QLiIpMlA=';

--
-- User Configurations
--






\unrestrict vdLmajnnu4w0j7JVtcwW4ITUMEkE3udYLYCkgnQtM7hPcAyQt6pAJYCDGBIZg4T

--
-- PostgreSQL database cluster dump complete
--

