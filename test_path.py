import os

path1 = r'C:\Users\Malik\Pictures\Screenshots\dashboard.png'
path2 = '/mnt/c/Users/Malik/Pictures/Screenshots/dashboard.png'

print(f"Windows path exists: {os.path.exists(path1)}")
print(f"WSL path exists: {os.path.exists(path2)}")
