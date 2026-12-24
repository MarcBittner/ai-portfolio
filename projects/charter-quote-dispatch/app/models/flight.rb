class Flight < ActiveRecord::Base
  belongs_to :workspace
  belongs_to :aircraft
  belongs_to :quote, optional: true
end
