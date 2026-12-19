CREATE SCHEMA spatial_brain;
CREATE TABLE spatial_brain.events(seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,device uuid NOT NULL,id uuid NOT NULL,payload jsonb NOT NULL,UNIQUE(device,id));
