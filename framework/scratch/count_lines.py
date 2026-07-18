import os

def count_lines(directory):
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith('.py'):
                path = os.path.join(root, file)
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        lines = len(f.readlines())
                    print(f"{path.replace('\\', '/')}: {lines} lines")
                except Exception as e:
                    print(f"{path.replace('\\', '/')}: error reading lines ({e})")

count_lines('framework/core')
