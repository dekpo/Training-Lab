FROM composer:2 AS deps
WORKDIR /opt/deps
COPY composer.json composer.lock ./
RUN composer install --no-interaction --no-scripts --ignore-platform-reqs

FROM php:8.4-cli
COPY --from=deps /opt/deps/vendor /opt/deps/vendor
COPY security.php /opt/deps/security.php
ENV PATH=/opt/deps/vendor/bin:$PATH
