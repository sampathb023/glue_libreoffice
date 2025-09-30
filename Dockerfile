# AWS Glue DOCX to PDF Converter
FROM --platform=linux/amd64 public.ecr.aws/glue/aws-glue-libs:glue_libs_4.0.0_image_01

# Switch to root for installations
USER root

# Install system dependencies and LibreOffice in one layer
RUN yum update -y && \
    yum install -y wget tar zip unzip libXinerama libXext libSM libICE libXrender libXrandr fontconfig && \
    yum clean all

# Set LibreOffice version
ENV LIBREOFFICE_VERSION=7.6.7.2

# Download and install LibreOffice
WORKDIR /tmp
RUN wget https://downloadarchive.documentfoundation.org/libreoffice/old/${LIBREOFFICE_VERSION}/rpm/x86_64/LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm.tar.gz && \
    tar -xvzf LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm.tar.gz && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libreoffice7.6-ure-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libobasis7.6-ooofonts-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libobasis7.6-core-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libobasis7.6-images-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libobasis7.6-writer-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libreoffice7.6-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    yum localinstall -y LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm/RPMS/libreoffice7.6-writer-${LIBREOFFICE_VERSION}-2.x86_64.rpm && \
    rm -rf LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm*

# Install Python dependencies
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install -r /tmp/requirements.txt

# Copy application files
COPY docx_to_pdf_converter.py /home/glue_user/docx_to_pdf_converter.py
RUN chmod +x /home/glue_user/docx_to_pdf_converter.py

# Setup AWS configuration
COPY combined.pem* /home/glue_user/
RUN if [ -f /home/glue_user/combined.pem ]; then chmod 600 /home/glue_user/combined.pem; fi && \
    mkdir -p /home/glue_user/.aws

# Set environment variables
ENV AWS_SHARED_CREDENTIALS_FILE=/home/glue_user/.aws/credentials
ENV AWS_CONFIG_FILE=/home/glue_user/.aws/config
ENV AWS_DEFAULT_REGION=us-east-1

# Verify LibreOffice installation
RUN /opt/libreoffice7.6/program/soffice --headless --version

# Switch back to glue_user
USER glue_user
WORKDIR /home/glue_user
