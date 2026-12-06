tag @s add SpawnForbidden
summon minecraft:husk
# Upstream moves the forbidden rider outside deserts. The vehicle is only a position source.
execute unless biome ~ ~ ~ minecraft:desert at @n[type=minecraft:camel_husk] run tp @s ~ ~-1000 ~
