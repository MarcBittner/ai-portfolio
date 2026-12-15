namespace :demo do
  desc "Restore the seeded demo data"
  task reset: :environment do
    Demo.reset!
  end
end
