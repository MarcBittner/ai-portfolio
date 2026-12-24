class Quote < ActiveRecord::Base
  belongs_to :workspace
  belongs_to :aircraft
end
