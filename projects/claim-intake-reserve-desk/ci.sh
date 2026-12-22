ci_ruby "bin/rails test && bundle exec brakeman -q --no-pager --exit-on-warn"
cd web; ci_node; cd ..
