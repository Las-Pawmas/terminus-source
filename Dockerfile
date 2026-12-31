# syntax = docker/dockerfile:1.4

FROM docker.io/library/node:26.15.1-trixie-slim@sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e AS assets
WORKDIR /assets
COPY .node-version package.json package-lock.json ./
RUN test "$(node -p process.versions.node)" = "$(cat .node-version)" && npm ci

FROM docker.io/library/ruby:4.0.10-slim@sha256:a8dbaa17068941812c9eeee3cfccf8ee4e46ca862eb70edf12659bc261b49f57 AS base

LABEL org.opencontainers.image.base.name=terminus
LABEL org.opencontainers.image.title=Terminus
LABEL org.opencontainers.image.description="A TRMNL server."
LABEL org.opencontainers.image.authors="Las Pawmas and Terminus contributors"
LABEL org.opencontainers.image.vendor="Las Pawmas"

ENV LANG=C.UTF-8
ENV RACK_ENV=production
ENV HANAMI_ENV=production
ENV HANAMI_SERVE_ASSETS=true
ENV BUNDLE_DEPLOYMENT=1
ENV BUNDLE_PATH=/usr/local/bundle
ENV BUNDLE_WITHOUT="development:quality:test:tools"

WORKDIR /app

SHELL ["/bin/bash", "-o", "errexit", "-o", "nounset", "-o", "pipefail", "-c"]

RUN <<STEPS
  apt-get update -qq
  apt-get install --no-install-recommends -y \
  chromium \
  curl \
  fonts-noto-cjk \
  git \
  gnupg2 \
  imagemagick \
  libjemalloc2 \
  locales \
  lsb-release \
  procps
  curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc | gpg --dearmor -o /usr/share/keyrings/postgresql-keyring.gpg
  echo "deb [signed-by=/usr/share/keyrings/postgresql-keyring.gpg] https://apt.postgresql.org/pub/repos/apt $(lsb_release -cs)-pgdg main" > /etc/apt/sources.list.d/pgdg.list
  apt-get update -qq
  apt-get install --no-install-recommends -y postgresql-client-18
  rm -rf /var/lib/apt/lists /var/cache/apt/archives
STEPS

# Load the application restrictions alongside Debian's resource limits.
COPY config/imagemagick/policy.xml /etc/terminus/imagemagick/policy.xml
ENV MAGICK_CONFIGURE_PATH=/etc/terminus/imagemagick
RUN --mount=type=bind,source=scripts/check-imagemagick,target=/check-imagemagick bash /check-imagemagick

FROM base AS build

RUN <<STEPS
  apt-get update -qq \
  && apt-get install --no-install-recommends -y build-essential \
  libpq-dev \
  libyaml-dev \
  pkg-config
  rm -rf /var/lib/apt/lists /var/cache/apt/archives
STEPS

COPY .ruby-version Gemfile Gemfile.lock ./

RUN <<STEPS
  bundle install
  rm -rf "${BUNDLE_PATH}"/ruby/*/cache "${BUNDLE_PATH}"/ruby/*/bundler/gems/*/.git
STEPS

COPY . .
COPY --from=assets /assets/node_modules /app/node_modules
# Hanami compiles assets at startup. Only the Node executable is needed there.
COPY --from=assets /usr/local/bin/node /usr/local/bin/node

FROM build AS development
COPY --from=assets /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

ENV RACK_ENV=development
ENV HANAMI_ENV=development
ENV BUNDLE_DEPLOYMENT=0
ENV BUNDLE_WITHOUT=""

RUN <<STEPS
  bundle install
STEPS

FROM base
# Ruby ships a debugger outside the application bundle. Keep it in development only.
RUN gem uninstall debug --all --executables --install-dir "$(ruby -e 'print Gem.default_dir')" && \
    ruby -e 'abort "debug still installed" unless Gem::Specification.find_all_by_name("debug").empty?'
ARG SOURCE_REVISION=local
ARG TERMINUS_VERSION=0.90.0
ENV GIT_TAG=${TERMINUS_VERSION} GIT_LATEST_SHA=${SOURCE_REVISION}
LABEL org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.version="${TERMINUS_VERSION}-lp.${SOURCE_REVISION}" \
      org.opencontainers.image.source="https://github.com/Las-Pawmas/terminus-source"
COPY --from=assets /usr/local/bin/node /usr/local/bin/node
COPY --from=build "${BUNDLE_PATH}" "${BUNDLE_PATH}"
COPY --from=build /app /app

RUN <<STEPS
  mkdir -p /app/log
  mkdir -p /app/public/assets
  mkdir -p /app/public/fonts
  mkdir -p /app/public/uploads
  mkdir -p /app/public/uploads/cache
  mkdir -p /app/tmp
STEPS

RUN groupadd --system --gid 1000 app && \
    useradd app --uid 1000 --gid 1000 --create-home --shell /bin/bash && \
    chown -R app:app . log public tmp

USER 1000:1000

# Bind the private release policy to the tested restrictions in the final stage.
RUN echo "672da614c6f495ad8b004120338ac6381402464891165be1b8f9fce5b2eaa1bb  /etc/terminus/imagemagick/policy.xml" | sha256sum -c - && \
    bash scripts/check-imagemagick
LABEL io.las-pawmas.imagemagick-policy-sha256="672da614c6f495ad8b004120338ac6381402464891165be1b8f9fce5b2eaa1bb"

ENTRYPOINT ["scripts/docker/entrypoint"]

EXPOSE 2300

CMD ["bundle", "exec", "puma", "--config", "./config/puma.rb"]
