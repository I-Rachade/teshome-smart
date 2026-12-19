-- Tension de la batterie mesurée par le boîtier (entrée 10 à 60 V), pour les maisons dont le
-- convertisseur ne donne pas le pourcentage, ou qui préfèrent le calculer d'après la tension.
ALTER TABLE telemetry ADD COLUMN battery_v REAL;
