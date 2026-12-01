# Image de DÉMONSTRATION : données fictives, aucun identifiant ni donnée Garmin.
FROM python:3.13-slim
# pas /app : l'URL des cartes (/app/static/...) serait prise pour un fichier local
WORKDIR /srv/garmin-viz

# garminconnect (synchro) est volontairement exclu de l'image
COPY requirements.txt .
RUN grep -v '^garminconnect' requirements.txt > /tmp/req.txt && pip install --no-cache-dir -r /tmp/req.txt

COPY app.py .
COPY garmin_viz/ garmin_viz/
COPY .streamlit/ .streamlit/
COPY demo/make_demo.py demo/

RUN python demo/make_demo.py demo_data && useradd -m -u 1000 app && mkdir static && chown app static
USER app

ENV GARMIN_VIZ_DATA=demo_data GARMIN_VIZ_DEMO=1 PORT=8501
EXPOSE 8501
CMD ["sh", "-c", "exec streamlit run app.py --server.headless true --server.address 0.0.0.0 --server.port ${PORT} --browser.gatherUsageStats false"]
