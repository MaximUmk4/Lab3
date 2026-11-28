@app.post("/process", response_class=HTMLResponse)
async def process_form(
    request: Request,
    scale: float = Form(...),
    resp: str = Form(""),
    file: UploadFile = File(...),
):
    # Проверяем, что токен капчи не пустой
    if not resp:
        raise HTTPException(
            status_code=400,
            detail="Капча не пройдена. Пожалуйста, поставьте галочку 'Я не робот'."
        )

    if IS_PRODUCTION and SECRET_KEY:
        payload = {"secret": SECRET_KEY, "response": resp}
        try:
            r = requests.post(
                url="https://www.google.com/recaptcha/api/siteverify",
                data=payload,
                timeout=10
            )
            result = r.json()
            if not result.get("success"):
                error_codes = result.get('error-codes', ['unknown'])
                # Даём понятное сообщение для каждой ошибки
                if 'invalid-input-response' in error_codes:
                    msg = "Токен капчи недействителен. Обновите страницу и пройдите капчу заново."
                elif 'timeout-or-duplicate' in error_codes:
                    msg = "Капча устарела или уже использована. Обновите страницу."
                elif 'missing-input-response' in error_codes:
                    msg = "Капча не пройдена. Поставьте галочку 'Я не робот'."
                else:
                    msg = f"Ошибка капчи: {error_codes}"
                raise HTTPException(status_code=400, detail=msg)
        except requests.exceptions.RequestException as e:
            print(f"⚠️  Не удалось связаться с Google: {e}")
            raise HTTPException(status_code=500, detail="Сеть до Google недоступна")

    data = await file.read()
    res_img, orig_graph, res_graph = process_image(data, scale, file.filename)

    return templates.TemplateResponse(request, "result.html", {
        "res_img": res_img,
        "orig_graph": orig_graph,
        "res_graph": res_graph,
        "scale": scale,
    })