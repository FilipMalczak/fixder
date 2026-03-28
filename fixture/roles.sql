--
-- PostgreSQL database cluster dump
--

\restrict EOgdDWE3scJdqGRCZyKi7amaLlSJJHAYiKgUu6cug6wvu3AO0EWjYyDUBIJvgk0

SET default_transaction_read_only = off;

SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;

--
-- Roles
--

CREATE ROLE fider_admin;
ALTER ROLE fider_admin WITH SUPERUSER INHERIT CREATEROLE CREATEDB LOGIN REPLICATION BYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:DJkJFvimuTICPgfVJJgHKA==$UXFAs4Ekj55vdMad84MZwhTLBVFmn+ht6CPywUKVQKc=:unYCc7dFCIx7SngIK/VOE8USaZ7NRDatgyuGc8DZhh4=';
CREATE ROLE fider_ro;
ALTER ROLE fider_ro WITH NOSUPERUSER INHERIT NOCREATEROLE NOCREATEDB LOGIN NOREPLICATION NOBYPASSRLS PASSWORD 'SCRAM-SHA-256$4096:P4NkdyybrwskF1JLU3jtAQ==$qu8UiDps2mlZeeFFZTwJjh670QW96JZxgavjhDahQHA=:fb1slJkKD+DUJLPkF9qoahVh3Nlj7PHBAp4MSYJHo+U=';

--
-- User Configurations
--






\unrestrict EOgdDWE3scJdqGRCZyKi7amaLlSJJHAYiKgUu6cug6wvu3AO0EWjYyDUBIJvgk0

--
-- PostgreSQL database cluster dump complete
--

