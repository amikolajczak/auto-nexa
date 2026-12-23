# Polityka danych (demo)

## Jakie dane zbieramy

Adres e-mail konta, treść ogłoszeń, metadane zdjęć (klucz obiektu w storage) oraz logi techniczne zidentyfikowane przez request_id.

## Przechowywanie

Dane ofert są w PostgreSQL. Pliki zdjęć są przechowywane poza bazą danych, na dysku serwera lub w magazynie obiektów zgodnym z S3, zależnie od wdrożenia. Hasła są hashowane (bcrypt).

## Retencja

W środowisku demo dane mogą być czyszczone przy restarcie wolumenów Dockera. Nie używaj prawdziwych danych osobowych ani prawdziwych numerów VIN klientów.

## AI

Zapytania do copilota mogą być wysyłane do Anthropic Claude API, jeśli skonfigurowano klucz. Bez klucza działa tryb stub/offline do demonstracji.
