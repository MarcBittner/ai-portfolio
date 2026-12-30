def _s(name, said, place, script, log=""):
    return {"name": name, "said": said, "place": place, "script": script, "log": log}


SAMPLES = [
    _s("Coins vanish after rejoining", "Some players come back with zero coins. It never happens when I test.", "server", """local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local store = DataStoreService:GetDataStore("Coins")

Players.PlayerAdded:Connect(function(player)
	local stats = Instance.new("Folder")
	stats.Name = "leaderstats"
	stats.Parent = player
	local coins = Instance.new("IntValue")
	coins.Name = "Coins"
	coins.Value = store:GetAsync(player.UserId) or 0
	coins.Parent = stats
end)

Players.PlayerRemoving:Connect(function(player)
	wait(1)
	store:SetAsync(player.UserId, player.leaderstats.Coins.Value)
end)
""", "ServerScriptService.Coins:11: DataStoreService: request failed"),
    _s("Shop button does nothing", "The buy button works for me but not for my friend on an old phone.", "gui", """local ReplicatedStorage = game:GetService("ReplicatedStorage")
local button = script.Parent

button.Activated:Connect(function()
	ReplicatedStorage.BuyItem:FireServer("sword")
end)
""", "BuyItem is not a valid member of ReplicatedStorage \"ReplicatedStorage\""),
    _s("Whole game freezes", "The server locks up as soon as the round starts.", "server", """local status = game.ReplicatedStorage.Status
local timeLeft = 60

while true do
	if timeLeft > 0 then
		status.Value = "Round ends in " .. timeLeft
	end
end
""", "ServerScriptService.Round:4: Script timeout: exhausted allowed execution time"),
    _s("Players have endless coins", "Someone in my game has millions of coins. How?", "server", """local remote = game.ReplicatedStorage.AddCoins

remote.OnServerEvent:Connect(function(player, amount)
	player.leaderstats.Coins.Value += amount
end)
"""),
    _s("Lava brick errors", "Red errors fill the output when things fall into the lava.", "server", """local lava = workspace.Lava

lava.Touched:Connect(function(hit)
	hit.Parent.Humanoid.Health = 0
end)
""", "ServerScriptService.Lava:4: attempt to index nil with 'Health'"),
    _s("Welcome message never shows", "I want to greet each player by name and nothing happens.", "server", """local Players = game:GetService("Players")
local player = Players.LocalPlayer
print("Welcome " .. player.Name)
""", "ServerScriptService.Welcome:3: attempt to index nil with 'Name'"),
    _s("Settings do not save", "Music volume resets every time.", "client", """local DataStoreService = game:GetService("DataStoreService")
local store = DataStoreService:GetDataStore("Settings")
store:SetAsync("volume", 0.5)
""", "DataStoreService: can only be used from the server"),
    _s("Door stutters on one device", "The door animation stutters on a friend's console only.", "client", """local TweenService = game:GetService("TweenService")
local door = workspace:WaitForChild("Door")

local open = TweenService:Create(door, TweenInfo.new(1), { Transparency = 0.8 })
open:Play()
"""),
]
