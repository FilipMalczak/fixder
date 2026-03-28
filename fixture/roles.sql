--
-- PostgreSQL database cluster dump
--

\restrict kiSEerSg7gqoqos6w60QGV4Avk2irlWlkMOHh6T1JZpWv0xvEIdqOmlMeEGyGqf

SET default_transaction_read_only = off;

SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;

--
-- Roles
--

CREATE ROLE fider_admin;
ALTER ROLE fider_admin WITH SUPERUSER INHERIT CREATEROLE CREATEDB LOGIN REPLICATION BYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:xfOJQUIcgiNTDNTAySnxDQ==$LySkWUNlU2HaLeIFD9XEPzF2uB9ZQWknIswLymRhZZ8=:pG/ogZf2D99C7TspOeYHczuxKlSiVQGb1LS1lc0/1QY=';
CREATE ROLE fider_ro;
ALTER ROLE fider_ro WITH NOSUPERUSER INHERIT NOCREATEROLE NOCREATEDB LOGIN NOREPLICATION NOBYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:l7/I8EdJjoqrGDyYVUe5jQ==$fPb7JLQpBUuWgm2o4gpxhgCoUwjrXtarZOvpxCDfi4U=:IYBfVnH7nE3PLyhKpLwfvDPwN79k9Gz+rA/fVo/ZxOo=';

--
-- User Configurations
--






\unrestrict kiSEerSg7gqoqos6w60QGV4Avk2irlWlkMOHh6T1JZpWv0xvEIdqOmlMeEGyGqf

--
-- PostgreSQL database cluster dump complete
--

