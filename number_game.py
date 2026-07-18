import random

while True:
    num = random.randint(1, 100)
    b = 10
    while True:
        user_input = input("number?: ").strip()
        if not user_input.isdigit():
            print("error")
            continue
        a = int(user_input)
        
        if a < num:
            print("up")
            b -= 1
            print(b, "left")
        elif a > num:
            print("down")
            b -= 1
            print(b, "left")
        elif a == num:
            print("correct")
            break
            
        # 👈 기회 검사를 판단 직후인 여기에 두어야 0 left가 되는 순간 정확히 게임이 끝납니다!
        # 내부의 continue들을 지웠기 때문에 코드가 자연스럽게 여기까지 내려와 검사합니다.
        if b == 0:
            print("Game over number is", num)
            break
        
    re = input("again? (y/n): ").lower()
    if re != 'y':
        break
