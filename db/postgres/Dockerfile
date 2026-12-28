FROM postgres:17.12-bookworm

# TODO: enable file logging (issue with permissions, root always coming back)
# USER root
# COPY ./postgresql.conf /etc/postgresql/postgresql.conf
# RUN mkdir -p /var/log/postgres && \
#     touch /var/log/postgres/postgresql.log && \
#     chown -R postgres:postgres /var/log/postgres && \
#     chmod 755 -R /var/log/postgres \
#     && chown postgres:postgres /etc/postgresql/postgresql.conf

# USER postgres
# CMD ["postgres", "-c", "config_file=/etc/postgresql/postgresql.conf"]

