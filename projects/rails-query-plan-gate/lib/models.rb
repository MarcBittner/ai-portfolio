require "active_record"
require "active_support/all"

class Vehicle < ActiveRecord::Base
  has_many :service_entries
  has_many :issues
end

class ServiceEntry < ActiveRecord::Base
  belongs_to :vehicle
end

class FuelEntry < ActiveRecord::Base
  belongs_to :vehicle
end

class Issue < ActiveRecord::Base
  belongs_to :vehicle
end
