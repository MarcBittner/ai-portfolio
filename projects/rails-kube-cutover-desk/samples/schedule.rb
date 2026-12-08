# config/schedule.rb, installed into the host crontab by the deploy script
every 1.day, at: "3:30 pm" do
  runner "AchOriginator.new.run"
end

every 5.minutes do
  command "ssh deploy@10.0.4.21 /opt/scripts/rotate_exports.sh"
end
